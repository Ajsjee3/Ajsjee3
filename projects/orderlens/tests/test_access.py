import pytest
from conftest import order
from fastapi.testclient import TestClient

from orderlens.config import DEMO_KEY, Settings
from orderlens.main import create_app
from orderlens.migrations import upgrade_database

WRITER = "writer-key-for-local-tests"
READER = "reader-key-for-local-tests"


@pytest.fixture
def api(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'roles.db'}"
    upgrade_database(url)
    monkeypatch.setenv("ORDERLENS_DATABASE_URL", url)
    monkeypatch.setenv("ORDERLENS_API_KEY", WRITER)
    monkeypatch.setenv("ORDERLENS_READ_ONLY_API_KEY", READER)
    with TestClient(create_app()) as client:
        yield client


def test_reader_can_inspect_but_cannot_change_orders(api):
    auth = {"X-API-Key": READER}
    data = {"rows": [order()]}
    assert api.post("/v1/ingestions", json=data, headers=auth).status_code == 403
    url = "/v1/ingestions?include_outcomes=true"
    assert api.post(url, json=data, headers=auth).status_code == 403
    assert api.post("/v1/ingestions/preview", headers=auth, content=b"bad").status_code == 403
    assert api.get("/v1/quality", headers=auth).json()["runs"] == 0
    run = api.post("/v1/ingestions", json=data, headers={"X-API-Key": WRITER})
    assert run.json()["accepted"] == 1
    assert api.get("/v1/runs/" + run.json()["run_id"], headers=auth).status_code == 200
    assert api.get("/v1/orders", headers=auth).json()["orders"][0]["order_id"] == "A1"
    assert api.get("/v1/metrics", headers=auth).json()["summary"]["total_orders"] == 1
    assert api.get("/v1/brief", headers=auth).json()["action_executed"] is False
    for endpoint in ("search", "answer"):
        response = api.post(f"/v1/knowledge/{endpoint}", json={"query": "배송 지연"}, headers=auth)
        assert response.status_code == 200
    assert api.get("/v1/quality", headers=auth).json()["runs"] == 1


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-API-Key": "wrong"},
        {"X-API-Key": DEMO_KEY},
        [("X-API-Key", WRITER), ("X-API-Key", READER)],
    ],
)
def test_invalid_credentials_cannot_read_or_write(api, headers):
    assert api.get("/ready", headers=headers).status_code == 200
    assert api.get("/v1/orders", headers=headers).status_code == 401
    response = api.post("/v1/ingestions", json={"rows": [order()]}, headers=headers)
    assert response.status_code == 401
    assert WRITER not in response.text and READER not in response.text


@pytest.mark.parametrize(
    ("writer", "reader"),
    [
        (WRITER, WRITER),
        (DEMO_KEY, READER),
        (WRITER, DEMO_KEY),
        (WRITER, "short"),
        (WRITER, " " * 16),
    ],
)
def test_invalid_pair_fails_before_startup(monkeypatch, writer, reader):
    monkeypatch.setenv("ORDERLENS_API_KEY", writer)
    monkeypatch.setenv("ORDERLENS_READ_ONLY_API_KEY", reader)
    with pytest.raises(ValueError):
        Settings.from_env()


def test_legacy_mode_does_not_enable_an_extra_key(client):
    assert client.get("/v1/orders", headers={"X-API-Key": READER}).status_code == 401
    assert client.post("/v1/ingestions", json={"rows": [order()]}).status_code == 200
