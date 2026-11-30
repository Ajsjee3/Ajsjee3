import pytest
from fastapi.testclient import TestClient
from test_retail_analytics import loaded_database

from orderlens.config import Settings
from orderlens.main import create_app

PARAMS = {"country": "Germany", "start_at_local": "2011-01-01T00:00:00",
          "end_at_local_exclusive": "2012-01-01T00:00:00"}


def test_retail_http_contract_with_loaded_rows(tmp_path):
    app = create_app(Settings(database_url=loaded_database(tmp_path), api_key="test-key"))
    with TestClient(app, headers={"X-API-Key": "test-key"}) as client:
        response = client.get("/v1/retail/summary", params=PARAMS)
        assert response.status_code == 200
        assert response.json() == {**PARAMS, "currency": "GBP", "line_count": 2,
                                   "quantity": 5, "signed_line_amount": "8.500000"}
        trimmed = client.get("/v1/retail/summary", params={**PARAMS, "country": " Germany "})
        assert trimmed.json() == response.json()
        assert client.get("/v1/retail/summary", params=PARAMS).json() == response.json()
        empty = client.get("/v1/retail/summary", params={**PARAMS, "country": "Unknown"})
        assert empty.json()["signed_line_amount"] == "0"
        assert empty.json()["line_count"] == 0


@pytest.mark.parametrize("changes", [
    {"country": " "}, {"country": "a" * 121},
    {"start_at_local": "2012-01-01T00:00:00"},
    {"start_at_local": "2013-01-01T00:00:00"},
    {"start_at_local": "2011-01-01T00:00:00Z"},
    {"end_at_local_exclusive": "2012-01-01T00:00:00+09:00"},
    {"start_at_local": "not-a-date"},
])
def test_retail_query_rejects_invalid_scope(client, changes):
    assert client.get("/v1/retail/summary", params={**PARAMS, **changes}).status_code == 422


def test_retail_query_requires_parameters_and_authentication(client):
    assert client.get("/v1/retail/summary").status_code == 422
    client.headers.clear()
    assert client.get("/v1/retail/summary", params=PARAMS).status_code == 401
    assert client.get("/v1/retail/summary", params=PARAMS,
                      headers={"X-API-Key": "wrong"}).status_code == 401
