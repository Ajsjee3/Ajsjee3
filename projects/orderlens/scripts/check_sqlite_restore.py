"""격리된 SQLite 백업·복원 뒤 전체 DB와 API 응답 보존을 검증합니다."""

import csv
import json
import platform
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from orderlens.config import Settings
from orderlens.db import make_engine
from orderlens.main import create_app
from orderlens.migrations import upgrade_database
from orderlens.retail import COLUMNS, transform_file
from orderlens.retail_db import run_retail_load
from scripts.check_retail_recovery import _source_rows
from scripts.generate_demo import AS_OF, generate_rows


def responses(database_url: str, country: str = "Germany") -> dict:
    app = create_app(Settings(database_url=database_url))
    with TestClient(app, headers={"X-API-Key": Settings().api_key}) as client:
        result = {}
        for endpoint, params in [
            ("/ready", {}),
            ("/v1/metrics", {"as_of": AS_OF}),
            ("/v1/quality", {}),
            ("/v1/retail/sources", {}),
            ("/v1/retail/summary", {
                "country": country, "start_at_local": "2010-01-01T00:00:00",
                "end_at_local_exclusive": "2012-01-01T00:00:00",
            }),
        ]:
            response = client.get(endpoint, params=params)
            response.raise_for_status()
            result[endpoint] = response.json()
        orders = []
        offset = 0
        for _ in range(10):
            response = client.get("/v1/orders", params={
                "as_of": AS_OF, "limit": 17, "offset": offset,
            })
            response.raise_for_status()
            page = response.json()
            orders.extend(page["orders"])
            if not page["has_more"]:
                break
            offset = page["next_offset"]
        else:
            raise AssertionError("주문 페이지가 예상 범위 안에서 끝나지 않았습니다.")
        result["/v1/orders"] = orders
        return result


def main() -> None:
    # 경로 인자를 받지 않아 기존 사용자 DB를 대상으로 실행할 수 없습니다.
    with TemporaryDirectory(prefix="orderlens-restore-") as directory:
        root = Path(directory)
        live, backup, restored = (root / name for name in ("live.db", "backup.db", "restored.db"))
        url = f"sqlite:///{live}"
        upgrade_database(url)
        with TestClient(create_app(Settings(database_url=url)),
                        headers={"X-API-Key": Settings().api_key}) as client:
            response = client.post("/v1/ingestions", json={"rows": generate_rows()})
            response.raise_for_status()
            assert response.json()["accepted"] == 300

        source = root / "retail.csv"
        with source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(_source_rows())
        processed = root / "processed"
        transform_file(source, processed)
        engine = make_engine(url)
        try:
            assert run_retail_load(engine, processed)["inserted"] == 2
        finally:
            engine.dispose()
        before = responses(url)
        assert len(before["/v1/orders"]) == 120
        assert before["/v1/retail/summary"]["signed_line_amount"] == "2.500000"

        # 앱 연결이 닫힌 뒤 SQLite backup API 사용. 파일 복사·운영 DB 덮어쓰기 아님.
        with closing(sqlite3.connect(live)) as original:
            dump_before = list(original.iterdump())
            with closing(sqlite3.connect(backup)) as target:
                original.backup(target)
            original.execute("DELETE FROM retail_lines WHERE country = 'Germany'")
            original.commit()
        changed = responses(url)
        assert changed["/v1/retail/summary"]["line_count"] == 0
        assert changed != before, "백업 후 원본 변경이 재현되지 않았습니다."

        with closing(sqlite3.connect(f"{backup.as_uri()}?mode=ro", uri=True)) as saved:
            with closing(sqlite3.connect(restored)) as target:
                saved.backup(target)
                assert target.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                assert target.execute("PRAGMA foreign_key_check").fetchall() == []
                assert list(target.iterdump()) == dump_before, "스키마·전체 행이 달라졌습니다."
        assert responses(f"sqlite:///{restored}") == before, "복원된 앱의 조회 결과가 달라졌습니다."

    evidence = {
        "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                        "platform": platform.system()},
        "database": "temporary_sqlite",
        "transport": "in_process_asgi_testclient",
        "method": "sqlite3.Connection.backup; closed application connections",
        "orders": 120, "retail_lines_at_backup": 2,
        "original_germany_rows_after_delete": 0,
        "restored_germany_amount_gbp": "2.500000",
        "all_schema_and_rows_equal": True,
        "integrity_check": "ok", "foreign_key_violations": 0,
        "equal_responses": list(before),
        "limits": ["합성 입력·단일 프로세스·중지된 쓰기만 검증",
                   "PostgreSQL·동시 쓰기·손상 백업·오프사이트 보관·복구 시간 미검증",
                   "백업 이후 변경은 복원되지 않음; 운영용 복원 명령이 아님"],
    }
    output = Path("artifacts/sqlite_restore.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
