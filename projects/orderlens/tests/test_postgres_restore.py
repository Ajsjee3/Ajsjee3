import pytest

from scripts.postgres_restore import connection_options


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///example_test",
        "postgresql+psycopg://localhost/production",
        "postgresql+psycopg://localhost/orderlens_test?sslmode=require",
    ],
)
def test_restore_rejects_unsupported_target_before_connecting(url):
    with pytest.raises(ValueError):
        connection_options(url)


def test_restore_preserves_encoded_password_and_explicit_port():
    options = connection_options("postgresql+psycopg://tester:p%40ss@localhost:5433/demo_test")
    assert options == dict(
        host="localhost", port=5433, user="tester", password="p@ss", dbname="demo_test"
    )


def test_ci_uses_service_client_without_password_in_arguments(monkeypatch):
    from scripts.postgres_restore import client_command

    monkeypatch.setenv("ORDERLENS_PG_CONTAINER", "f" * 64)
    options = connection_options("postgresql+psycopg://tester:dummy@127.0.0.1/db_test")
    for binary in ("pg_dump", "pg_restore"):
        command = client_command(binary, options)
        assert command[:3] == ["docker", "exec", "-i"]
        assert command[-2:] == ["f" * 64, binary]
        assert "PGPASSWORD" in command and "dummy" not in " ".join(command)
    with pytest.raises(ValueError):
        client_command("pg_dump", dict(options, host="remote"))
    monkeypatch.setenv("ORDERLENS_PG_CONTAINER", "--privileged")
    with pytest.raises(ValueError):
        client_command("pg_restore", options)


def test_local_client_path(monkeypatch, tmp_path):
    from scripts.postgres_restore import client_command

    monkeypatch.delenv("ORDERLENS_PG_CONTAINER", raising=False)
    monkeypatch.setenv("ORDERLENS_PG_BIN", str(tmp_path))
    (tmp_path / "pg_dump").touch()
    assert client_command("pg_dump", {}) == [str(tmp_path / "pg_dump")]
    with pytest.raises(RuntimeError):
        client_command("pg_restore", {})


def test_refuse_connection_string_in_database_name():
    with pytest.raises(ValueError):
        connection_options("postgresql+psycopg://localhost/dbname=bad_test")
