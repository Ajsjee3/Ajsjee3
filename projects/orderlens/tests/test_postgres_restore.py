import pytest

from scripts.postgres_restore import connection_options


@pytest.mark.parametrize("url", [
    "sqlite:///example_test", "postgresql+psycopg://localhost/production",
    "postgresql+psycopg://localhost/orderlens_test?sslmode=require",
])
def test_restore_rejects_unsupported_target_before_connecting(url):
    with pytest.raises(ValueError):
        connection_options(url)


def test_restore_preserves_encoded_password_and_explicit_port():
    options = connection_options("postgresql+psycopg://tester:p%40ss@localhost:5433/demo_test")
    assert options == dict(host="localhost", port=5433, user="tester",
                           password="p@ss", dbname="demo_test")
