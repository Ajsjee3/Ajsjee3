"""전용 테스트 DB를 덤프해 새 임시 DB에 복원합니다. 원본은 변경하지 않습니다."""

import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy import MetaData, select
from sqlalchemy.engine import make_url

from orderlens.db import make_engine
from orderlens.migrations import check_model_matches_database, require_current_schema
from scripts.check_sqlite_restore import responses


def connection_options(database_url: str) -> dict:
    url = make_url(database_url)
    if url.drivername != "postgresql+psycopg" or not (url.database or "").endswith("_test"):
        raise ValueError("postgresql+psycopg 전용 _test DB만 허용합니다.")
    if not re.fullmatch(r"[a-zA-Z0-9_]+_test", url.database):
        raise ValueError("단순한 테스트 DB 이름만 허용합니다.")
    if url.query:
        raise ValueError("이 로컬 복원 실험에서는 URL query 옵션을 지원하지 않습니다.")
    return dict(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        dbname=url.database,
    )


def all_rows(database_url: str) -> dict:
    engine = make_engine(database_url)
    try:
        metadata = MetaData()
        metadata.reflect(engine)
        with engine.connect() as connection:
            return {
                table.name: connection.execute(
                    select(table).order_by(*table.primary_key.columns)
                ).all()
                for table in metadata.sorted_tables
            }
    finally:
        engine.dispose()


def client_command(name: str, options: dict) -> list[str]:
    """CI에서는 DB 서비스에 동봉된 같은 버전의 클라이언트를 사용합니다."""
    container = os.getenv("ORDERLENS_PG_CONTAINER")
    if container:
        if not re.fullmatch(r"[0-9a-f]{12,64}", container):
            raise ValueError("PostgreSQL 서비스 컨테이너 ID를 확인하세요.")
        if options["host"] != "127.0.0.1" or options["port"] != 5432:
            raise ValueError("컨테이너 검증은 127.0.0.1:5432 전용입니다.")
        # -i는 바이너리 스트림을 그대로 전달하고, 비밀번호는 인자에 넣지 않습니다.
        return [
            "docker",
            "exec",
            "-i",
            "-e",
            "PGHOST",
            "-e",
            "PGPORT",
            "-e",
            "PGUSER",
            "-e",
            "PGPASSWORD",
            container,
            name,
        ]
    binary = Path(os.getenv("ORDERLENS_PG_BIN", "/usr/lib/postgresql/16/bin")) / name
    if not binary.is_file():
        raise RuntimeError(f"{name} 실행 파일이 필요합니다. ORDERLENS_PG_BIN을 확인하세요.")
    return [str(binary)]


def verify_restore(database_url: str) -> dict:
    options = connection_options(database_url)
    dump = client_command("pg_dump", options)
    restore = client_command("pg_restore", options)
    before = all_rows(database_url)
    api_before = responses(database_url, "United Kingdom")
    assert len(api_before["/v1/orders"]) == 120
    assert api_before["/v1/retail/summary"]["signed_line_amount"] == "2.500000"
    restored_name = f"orderlens_restore_{uuid4().hex}_test"
    restored_url = (
        make_url(database_url).set(database=restored_name).render_as_string(hide_password=False)
    )
    environment = os.environ.copy()
    environment.update(
        PGHOST=str(options["host"]),
        PGPORT=str(options["port"]),
        PGUSER=options["user"] or "",
        PGPASSWORD=options["password"] or "",
    )
    created = False
    with psycopg.connect(**options, autocommit=True) as admin:
        server_version = admin.execute("SHOW server_version").fetchone()[0]
        try:
            admin.execute(
                sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                    sql.Identifier(restored_name)
                )
            )
            created = True
            with TemporaryDirectory(prefix="orderlens-pg-restore-") as directory:
                archive = Path(directory) / "backup.dump"
                with archive.open("wb") as output:
                    subprocess.run(
                        [
                            *dump,
                            "--format=custom",
                            "--no-owner",
                            "--no-acl",
                            "--no-password",
                            "--dbname",
                            options["dbname"],
                        ],
                        stdout=output,
                        stdin=subprocess.DEVNULL,
                        env=environment,
                        check=True,
                        timeout=60,
                    )
                assert all_rows(restored_url) == {}, "복원 대상이 비어 있지 않습니다."
                with archive.open("rb") as source:
                    subprocess.run(
                        [
                            *restore,
                            "--no-owner",
                            "--no-acl",
                            "--no-password",
                            "--exit-on-error",
                            "--single-transaction",
                            "--dbname",
                            restored_name,
                        ],
                        stdin=source,
                        env=environment,
                        check=True,
                        timeout=60,
                    )
            check_model_matches_database(restored_url)
            engine = make_engine(restored_url)
            try:
                revision = require_current_schema(engine)
            finally:
                engine.dispose()
            assert all_rows(restored_url) == before, "복원 후 전체 행이 달라졌습니다."
            assert responses(restored_url, "United Kingdom") == api_before
            assert all_rows(database_url) == before, "원본 DB가 변경됐습니다."
        finally:
            # 생성 성공한 이름만 삭제합니다. 이름 충돌/권한 오류면 기존 DB를 건드리지 않습니다.
            if created:
                admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(restored_name)))
        assert not admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (restored_name,)
        ).fetchone()
    return {
        "postgresql_version": server_version,
        "method": "pg_dump custom / pg_restore",
        "head_revision": revision,
        "all_table_rows_equal": True,
        "table_counts": {name: len(rows) for name, rows in before.items()},
        "model_matches_migration": True,
        "equal_responses": list(api_before),
        "source_unchanged": True,
        "temporary_database_removed": True,
        "transport": "in_process_asgi_testclient",
        "limits": [
            "합성 입력·쓰기 중지·같은 PostgreSQL 서버의 새 DB",
            "역할/권한·동시 쓰기·손상 백업·외부 보관·PITR·복구 시간 미검증",
        ],
    }
