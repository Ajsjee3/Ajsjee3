import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_retail_analytics import loaded_database

from orderlens.config import Settings
from orderlens.main import create_app
from orderlens.models import RetailImport

PARAMS = {"country": "Germany", "start_at_local": "2011-01-01T00:00:00",
          "end_at_local_exclusive": "2012-01-01T00:00:00"}


def test_retail_http_contract_with_loaded_rows(tmp_path):
    app = create_app(Settings(database_url=loaded_database(tmp_path), api_key="test-key"))
    with TestClient(app, headers={"X-API-Key": "test-key"}) as client:
        response = client.get("/v1/retail/summary", params=PARAMS)
        assert response.status_code == 200
        assert response.json() == {**PARAMS, "currency": "GBP", "line_count": 2,
                                   "quantity": 5, "signed_line_amount": "8.500000",
                                   "loaded_source_count": 1, "data_status": "available"}
        trimmed = client.get("/v1/retail/summary", params={**PARAMS, "country": " Germany "})
        assert trimmed.json() == response.json()
        assert client.get("/v1/retail/summary", params=PARAMS).json() == response.json()
        empty = client.get("/v1/retail/summary", params={**PARAMS, "country": "Unknown"})
        assert empty.json()["signed_line_amount"] == "0"
        assert empty.json()["line_count"] == 0
        assert empty.json()["data_status"] == "no_matching_rows"
        sources = client.get("/v1/retail/sources").json()
        assert len(sources["sources"]) == 1
        assert sources["sources"][0]["accepted_rows"] == 6
        assert sources["sources"][0]["currency"] == "GBP"
        assert len(sources["sources"][0]["source_sha256"]) == 64
        assert "source_url" not in sources["sources"][0]
        assert not sources["has_more"]


def test_not_loaded_is_distinct_from_no_matching_rows(client):
    result = client.get("/v1/retail/summary", params=PARAMS).json()
    assert result["loaded_source_count"] == 0
    assert result["data_status"] == "not_loaded"
    assert client.get("/v1/retail/sources").json()["sources"] == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_sources_reject_invalid_page(client, params):
    assert client.get("/v1/retail/sources", params=params).status_code == 422


def test_sources_require_auth(client):
    client.headers.clear()
    assert client.get("/v1/retail/sources").status_code == 401


def test_source_pages_and_empty_successful_import(tmp_path):
    app = create_app(Settings(database_url=loaded_database(tmp_path), api_key="test-key"))
    with TestClient(app, headers={"X-API-Key": "test-key"}) as client:
        with app.state.engine.begin() as connection:
            original = dict(connection.execute(select(RetailImport.__table__)).mappings().one())
            extra = {**original, "source_sha256": "0" * 64, "source_rows": 0,
                     "accepted_rows": 0, "rejected_rows": 0, "cancellation_rows": 0,
                     "accepted_signed_line_amount": 0, "cancellation_signed_line_amount": 0}
            connection.execute(RetailImport.__table__.insert(), extra)
        first = client.get("/v1/retail/sources", params={"limit": 1}).json()
        second = client.get("/v1/retail/sources", params={"limit": 1, "offset": 1}).json()
        assert first["sources"][0]["source_sha256"] == "0" * 64
        assert first["next_offset"] == 1 and first["has_more"]
        assert second["sources"][0]["source_sha256"] == original["source_sha256"]
        assert second["next_offset"] is None and not second["has_more"]
        assert client.get("/v1/retail/sources", params={"offset": 2}).json()["sources"] == []
        result = client.get("/v1/retail/summary", params=PARAMS).json()
        assert result["loaded_source_count"] == 2 and result["line_count"] == 2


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
