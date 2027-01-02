from pathlib import Path

import pytest
from sqlalchemy import event

from orderlens.order_csv import MAX_BYTES

URL = "/v1/ingestions/preview"
SAMPLE = Path("data/orders_sample.csv").read_bytes()
HEADER, FIRST, SECOND, THIRD = SAMPLE.decode().splitlines()


def preview(client, data=SAMPLE):
    return client.post(URL, headers={"Content-Type": "text/csv; charset=utf-8"}, content=data)


def test_preview_only_selects_and_matches_ingestion(client):
    statements = []
    event.listen(
        client.app.state.engine,
        "before_cursor_execute",
        lambda conn, cursor, sql, *args: statements.append(sql),
    )
    response = preview(client)
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    assert len(statements) == 1 and statements[0].startswith("SELECT")
    result = response.json()
    assert result["mapping"]["주문번호"] == "order_id"
    assert result["counts"] == dict(new=2, duplicate=1, invalid=0, conflict=0)
    assert [r["verdict"] for r in result["items"]] == ["new", "duplicate", "new"]
    rows = [r["order"] for r in result["items"] if r["verdict"] == "new"]
    assert rows[0]["order_id"] == "0007" and rows[0]["placed_at"] == "2026-09-01T00:00:00Z"
    assert client.get("/v1/quality").json()["runs"] == 0
    assert client.get("/v1/orders").json()["orders"] == []
    assert client.post("/v1/ingestions", json={"rows": rows}).json()["accepted"] == 2
    assert preview(client).json()["counts"]["duplicate"] == 3
    assert client.get("/v1/quality").json()["runs"] == 1
    reply = client.post(
        "/v1/assistant", json={"query": "지연 안내 초안 써줘", "as_of": "2026-09-08T00:00:00Z"}
    ).json()
    assert [r["source"] for r in reply["orders"]] == ["market_a", "market_b"]
    assert all(r["draft"] for r in reply["orders"]) and not reply["action_executed"]


def test_conflict_in_file_and_database_preserves_existing_version(client):
    other = FIRST.replace("12000", "9000")
    result = preview(client, "\n".join([HEADER, FIRST, other, SECOND])).json()
    assert [r["verdict"] for r in result["items"]] == ["new", "conflict", "duplicate"]
    # 미리보기와 저장 사이 다른 요청이 같은 버전을 먼저 저장한 경우
    row = result["items"][0]["order"]
    client.post("/v1/ingestions", json={"rows": [{**row, "amount_krw": 9000}]}).raise_for_status()
    assert preview(client).json()["counts"]["conflict"] == 2
    actual = client.post("/v1/ingestions", json={"rows": [row]}).json()
    assert actual["errors"][0]["code"] == "revision_conflict"
    assert client.get("/v1/orders").json()["orders"][0]["amount_krw"] == 9000


def test_bom_reordered_mixed_headers_and_quoted_fields(client):
    header = HEADER.replace("판매경로,주문번호", "order_id,판매경로")
    row = FIRST.replace("market_a,0007", '"0007",market_a')
    data = (header + "\r\n" + row).encode("utf-8-sig")
    assert preview(client, data).json()["items"][0]["order"]["order_id"] == "0007"


@pytest.mark.parametrize(
    "old,bad",
    [
        ("12000", "12.5"),
        ("12000", "9" * 5000),
        ("12000", "-3"),
        ("0007", "개인정보예시"),
        ("paid", "delivered"),
        ("2026-09-03T09:00:00+09:00", "1788220800"),
        ("2026-09-03T09:00:00+09:00", "2026-09-03T09:00:00"),
        ("2026-09-03T09:00:00+09:00", "0001-01-01T00:00:00+09:00"),
    ],
)
def test_invalid_row_identified_without_echo(client, old, bad):
    result = preview(client, "\n".join([HEADER, FIRST.replace(old, bad), FIRST]))
    assert result.status_code == 200 and "개인정보예시" not in result.text
    error, good = result.json()["items"]
    assert error["number"] == 1 and error["verdict"] == "invalid"
    assert error["reason"] and error["order"] is None and good["verdict"] == "new"
    assert client.get("/v1/quality").json()["runs"] == 0


@pytest.mark.parametrize(
    "content",
    [
        b"\xff",
        HEADER,
        HEADER + ",전화번호\n" + FIRST + ",민감정보",
        HEADER.replace("판매경로", "order_id") + "\n" + FIRST,
        HEADER + "\n" + FIRST + ",extra",
        HEADER + '\n"bad',
        HEADER + "\n" + (FIRST + "\n") * 501,
    ],
)
def test_malformed_file_rejected_without_saving(client, content):
    result = preview(client, content)
    assert result.status_code == 422 and "민감정보" not in result.text
    assert client.get("/v1/quality").json()["runs"] == 0


def test_limits_and_authentication(client):
    assert (
        preview(client, HEADER + "\n" + (FIRST + "\n") * 500).json()["counts"]["duplicate"] == 499
    )
    assert preview(client, b"x" * (MAX_BYTES + 1)).status_code == 413
    assert client.post(URL, json={}).status_code == 415
    client.headers["X-API-Key"] = "wrong"
    assert preview(client).status_code == 401
    del client.headers["X-API-Key"]
    assert preview(client).status_code == 401


def test_import_page_keeps_key_out_of_html_and_requests_local(client):
    page = client.get("/order-import")
    assert page.status_code == 200 and "test-orderlens-api-key" not in page.text
    assert "connect-src 'self'" in page.headers["Content-Security-Policy"]
    assert page.headers["Cache-Control"] == "no-store"
    assert 'href="/order-import"' in client.get("/assistant").text


def test_approval_after_another_import_keeps_the_original_csv_positions(client):
    sample = SAMPLE + FIRST.replace("0007", "0008").encode() + b"\n"
    items = preview(client, sample).json()["items"]
    new = [item for item in items if item["verdict"] == "new"]
    # 다른 요청이 원본 3행을 다른 금액으로, 4행을 같은 금액으로 먼저 저장합니다.
    other = [{**items[2]["order"], "amount_krw": 9200}, items[3]["order"]]
    assert client.post("/v1/ingestions", json={"rows": other}).json()["accepted"] == 2
    result = client.post(
        "/v1/ingestions?include_outcomes=true", json={"rows": [item["order"] for item in new]}
    ).json()
    assert result["errors"][0]["row_number"] == 2
    assert list(zip([item["number"] for item in new], result["outcomes"], strict=True)) == [
        (1, "accepted"), (3, "revision_conflict"), (4, "duplicate")
    ]
    orders = client.get("/v1/orders").json()["orders"]
    assert len(orders) == 3
    assert next(o for o in orders if o["source"] == "market_b")["amount_krw"] == 9200
