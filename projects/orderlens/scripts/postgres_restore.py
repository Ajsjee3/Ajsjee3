"""전용 테스트 DB를 덤프해 새 임시 DB에 복원합니다. 원본은 변경하지 않습니다."""

import os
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
    if url.query:
        raise ValueError("이 로컬 복원 실험에서는 URL query 옵션을 지원하지 않습니다.")
    return dict(host=url.host or "localhost", port=url.port or 5432,
                user=url.username, password=url.password, dbname=url.database)


def all_rows(database_url: str) -> dict:
    engine = make_engine(database_url)
    try:
        metadata = MetaData()
        metadata.reflect(engine)
        with engine.connect() as connection:
            return {table.name: connection.execute(
                select(table).order_by(*table.primary_key.columns)
            ).all() for table in metadata.sorted_tables}
    finally:
        engine.dispose()


def verify_restore(database_url: str) -> dict:
    options = connection_options(database_url)
    binaries = Path(os.getenv("ORDERLENS_PG_BIN", "/usr/lib/postgresql/16/bin"))
    for name in ("pg_dump", "pg_restore"):
        if not (binaries / name).is_file():
            raise RuntimeError(f"{name} 실행 파일이 필요합니다. ORDERLENS_PG_BIN을 확인하세요.")
    before = all_rows(database_url)
    api_before = responses(database_url, "United Kingdom")
    assert len(api_before["/v1/orders"]) == 120
    assert api_before["/v1/retail/summary"]["signed_line_amount"] == "2.500000"
    restored_name = f"orderlens_restore_{uuid4().hex}_test"
    restored_url = make_url(database_url).set(database=restored_name).render_as_string(
        hide_password=False
    )
    environment = os.environ.copy()
    environment.update(PGHOST=str(options["host"]), PGPORT=str(options["port"]),
                       PGUSER=options["user"] or "", PGPASSWORD=options["password"] or "")
    created = False
    with psycopg.connect(**options, autocommit=True) as admin:
        server_version = admin.execute("SHOW server_version").fetchone()[0]
        try:
            admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(restored_name)))
            created = True
            with TemporaryDirectory(prefix="orderlens-pg-restore-") as directory:
                archive = Path(directory) / "backup.dump"
                subprocess.run([str(binaries / "pg_dump"), "--format=custom", "--no-owner",
                                "--no-acl", "--file", str(archive), options["dbname"]],
                               env=environment, check=True, timeout=60)
                assert all_rows(restored_url) == {}, "복원 대상이 비어 있지 않습니다."
                subprocess.run([str(binaries / "pg_restore"), "--no-owner", "--no-acl",
                                "--exit-on-error", "--single-transaction", "--dbname",
                                restored_name, str(archive)],
                               env=environment, check=True, timeout=60)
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
        assert not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                                 (restored_name,)).fetchone()
    return {
        "postgresql_version": server_version, "method": "pg_dump custom / pg_restore",
        "head_revision": revision, "all_table_rows_equal": True,
        "table_counts": {name: len(rows) for name, rows in before.items()},
        "model_matches_migration": True, "equal_responses": list(api_before),
        "source_unchanged": True, "temporary_database_removed": True,
        "transport": "in_process_asgi_testclient",
        "limits": ["합성 입력·쓰기 중지·같은 PostgreSQL 서버의 새 DB",
                   "역할/권한·동시 쓰기·손상 백업·외부 보관·PITR·복구 시간 미검증"],
    }
