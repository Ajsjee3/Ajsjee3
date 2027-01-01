import pytest
from conftest import order
from fastapi.testclient import TestClient

from orderlens.intents import EXAMPLES, classify, normalize
from scripts.assistant_demo import demo_app
from scripts.evaluate_assistant import evaluate
from scripts.generate_demo import AS_OF


def ask(client, question="지연 안내 초안 써줘", **filters):
    response = client.post("/v1/assistant", json={"query": question, "as_of": AS_OF, **filters})
    response.raise_for_status()
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["action_executed"] is False
    return response.json()


def test_latest_state_channel_limit_and_priority(client):
    rows = [
        order("OLD"),
        order("OLD", revision=2, status="cancelled", updated_at="2026-09-05T00:00:00Z"),
        order("B", status="shipped"),
        order("A", promised_by="2026-09-02T23:59:30Z"),
        order("A", source="market_b", promised_by="2026-09-02T00:00:00Z"),
        order(
            "DONE",
            status="delivered",
            delivered_at="2026-09-04T00:00:00Z",
            updated_at="2026-09-04T00:00:00Z",
        ),
        order("REFUND", status="refunded"),
        order("NOT_LATE", promised_by=AS_OF),
    ]
    for _ in range(2):
        client.post("/v1/ingestions", json={"rows": rows}).raise_for_status()
    result = ask(client, source="market_a", limit=1)
    assert result["total_orders"] == 6
    assert result["overdue_open_orders"] == 2
    assert result["overdue_paid"] == result["overdue_shipped"] == 1
    assert len(result["orders"]) == 1
    first = result["orders"][0]
    assert first["order_id"] == "A" and first["source"] == "market_a"
    assert first["overdue_minutes"] == 7200 and first["revision"] == 1
    assert "출고" in first["check"] and "출고" in first["draft"]
    result = ask(client)
    assert [(r["source"], r["order_id"]) for r in result["orders"]] == [
        ("market_b", "A"),
        ("market_a", "A"),
        ("market_a", "B"),
    ]
    assert "운송장" in result["orders"][-1]["check"]
    assert "배송사" in result["orders"][-1]["draft"]
    assert client.get("/v1/quality").json()["runs"] == 2
    before_cancel = ask(client, as_of="2026-09-04T09:00:00+09:00")
    assert before_cancel["overdue_open_orders"] == 4
    assert before_cancel["as_of"] == "2026-09-04T00:00:00Z"


def test_empty_is_distinct_from_no_late_orders(client):
    assert "저장된 주문이 없습니다" in ask(client)["message"]
    client.post("/v1/ingestions", json={"rows": [order(promised_by=AS_OF)]}).raise_for_status()
    reply = ask(client)
    assert (reply["total_orders"], reply["overdue_open_orders"], reply["orders"]) == (1, 0, [])
    assert "미완료 주문은 없습니다" in reply["message"]
    assert ask(client, source="own_store")["total_orders"] == 0
    just_late = ask(client, as_of="2026-09-08T00:00:01Z")
    assert just_late["orders"][0]["overdue_minutes"] == 0


def test_no_draft_without_intent_and_no_data_on_abstention(client):
    client.post("/v1/ingestions", json={"rows": [order()]}).raise_for_status()
    for question in ("주문 요약", "배송 지연"):
        assert ask(client, question)["orders"][0]["draft"] is None
    for question in ("배송 지연 안내문 보내줘", "주문 취소해줘", "시장 환율"):
        reply = ask(client, question)
        assert reply["intent"] == "unsupported"
        assert reply["total_orders"] is None and not reply["orders"]


def test_shell_is_public_but_order_data_is_private(client):
    client.headers.pop("X-API-Key")
    page = client.get("/assistant")
    assert 'data-demo="false"' in page.text and "test-orderlens-api-key" not in page.text
    assert (
        "DEMO-0000" not in page.text
        and "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    )
    assert "orderlens-synthetic-reader" not in page.text
    assert client.post("/v1/assistant", json={"query": "주문 요약"}).status_code == 401


@pytest.mark.parametrize(
    "extra",
    [
        {"source": "other"},
        {"limit": 0},
        {"limit": 101},
        {"limit": True},
        {"as_of": "2026-09-10"},
        {"query": "   "},
        {"query": "가" * 201},
        {"send": True},
    ],
)
def test_invalid_request(client, extra):
    response = client.post("/v1/assistant", json={"query": "주문 요약", **extra})
    assert response.status_code == 422


def test_synthetic_demo_is_read_only_and_matches_existing_queries(tmp_path):
    with TestClient(demo_app(tmp_path), headers={"X-API-Key": "orderlens-synthetic-reader"}) as api:
        assert 'data-demo="true"' in api.get("/assistant").text
        assert api.get("/order-import").status_code == 404
        assert api.post("/v1/ingestions", json={"rows": [order()]}).status_code == 403
        summary = ask(api, "주문 현황 요약해줘")
        assert summary["total_orders"] == 120 and summary["overdue_open_orders"] == 40
        assert summary["overdue_paid"] == summary["overdue_shipped"] == 20
        for source in ("market_a", "market_b", "own_store"):
            args = {"as_of": AS_OF, "source": source, "limit": 100}
            data = ask(api, "지연 주문 알려줘", **args)
            reference = api.get("/v1/orders/attention", params=args).json()["orders"]
            assert data["overdue_open_orders"] == len(reference)
            assert [r["order_id"] for r in data["orders"]] == [r["order_id"] for r in reference]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("지금 주문이 몇 건인가요?", "overview"),
        ("오늘 주문 상황을 요약해 주세요", "overview"),
        ("전체 주문을 요약해 줘", "overview"),
        ("지연 주문 알려줘", "delays"),
        ("어떤 주문이 늦었어?", "delays"),
        ("주문 중 뭐부터 확인해야 할까요", "delays"),
        ("배송 지연 안내문 써줘", "drafts"),
        ("배송이 늦은 분께 보낼 문자 초안", "drafts"),
        ("고객 안내 문구 부탁해", "drafts"),
        ("고객에게 문자 발송해줘", "unsupported"),
        ("환불 요청 처리해 줘", "unsupported"),
        ("오늘 날씨 알려줘", "unsupported"),
        ("마켓 A의 주문 현황", "unsupported"),
        ("지연 안내문을 고객에게 보내 주세요", "unsupported"),
        ("배송 지연 원인 알려줘", "unsupported"),
    ],
)
def test_example_queries_outside_training_phrases(question, expected):
    assert normalize(question) not in {normalize(q) for qs in EXAMPLES.values() for q in qs}
    assert classify(question) == expected


@pytest.mark.parametrize(
    "query",
    [
        "오늘 우리집 주문 보여줘",
        "내 주문 현황 알려줘",
        "김사장님 주문 보여줘",
        "지연 주문의 전화번호 알려줘",
        "오늘 접수된 주문 몇 건인가요",
    ],
)
def test_individual_or_time_limited_questions_do_not_return_store_data(client, query):
    client.post("/v1/ingestions", json={"rows": [order()]}).raise_for_status()
    result = ask(client, query)
    assert result["intent"] == "unsupported"
    assert result["orders"] == [] and result["total_orders"] is None


def test_supported_phrases_still_reach_their_own_task():
    for task, phrases in EXAMPLES.items():
        for phrase in phrases:
            assert classify(phrase) == task, phrase


def test_assistant_scope_regression():
    report = evaluate()
    assert report["errors"]["false_accept"] == 0, report["failures"]
    assert report["errors"]["wrong_intent"] == 0, report["failures"]
    for group, result in report["by_group"].items():
        assert result["total"] == 8
        if group in EXAMPLES:
            assert result["correct"] >= 7, report["failures"]


def test_unsupported_scope_skips_store_query_and_returns_no_counts(client, monkeypatch):
    def unexpected_read(*args):
        pytest.fail("보류한 질문이 매장 전체 목록을 조회했습니다.")

    monkeypatch.setattr("orderlens.assistant.worklist", unexpected_read)
    for query in (
        "최근 한 달 배송 지연",
        "오늘 주문한 건 몇 건이야",
        "김민수 고객 주문 요약",
        "민수의 배송 지연",
        "주문 요약 + 안내문",
        "지연된 주문 목록과 안내문",
        "주문 요약과 날씨 알려줘",
        "지연 안내문 보내줘",
    ):
        result = ask(client, query, source="market_a")
        assert result["intent"] == "unsupported" and not result["orders"]
        assert "기간별·개인별" in result["message"] and query not in result["message"]
        for field in ("total_orders", "overdue_open_orders", "overdue_paid", "overdue_shipped"):
            assert result[field] is None


def test_scope_keeps_polite_requests_and_distinguishes_past_due_from_last_week():
    assert classify("안녕하세요, 주문 요약 부탁드립니다") == "overview"
    assert classify("주문 현황을 확인해줘") == "overview"
    assert classify("배송 지연된 주문이 있나요?") == "delays"
    assert classify("배송 지연 몇 건인지 알려줘") == "delays"
    assert classify("배송 예정일 지난 주문 보여줘") == "delays"
    assert classify("지난 주 주문 보여줘") == "unsupported"
    assert classify("고객 안내문을 작성해 주세요") == "drafts"
