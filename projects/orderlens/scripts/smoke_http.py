"""임시 Uvicorn 서버의 실제 HTTP 경로를 확인하고 종료합니다."""

import csv
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from orderlens.db import make_engine
from orderlens.grounded_answer import contract_errors
from orderlens.migrations import upgrade_database
from orderlens.retail import COLUMNS, transform_file
from orderlens.retail_db import run_retail_load
from scripts.evaluate_assistant import evaluate
from scripts.generate_demo import AS_OF, generate_rows


def request(port, method, path, payload=None, authenticated=True):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json"}
    if authenticated:
        headers["X-API-Key"] = "orderlens-http-smoke-key"
    try:
        connection.request(
            method, path, body=json.dumps(payload) if payload else None, headers=headers
        )
        response = connection.getresponse()
        return (
            response.status,
            json.loads(response.read()),
            bool(response.getheader("X-Request-ID")),
        )
    finally:
        connection.close()


def check_order_pages(port, expected_orders, limit=17):
    params = {"as_of": AS_OF, "limit": limit, "offset": 0}
    seen = []
    for page_number in range(1, expected_orders // limit + 2):
        status, result, _ = request(port, "GET", f"/v1/orders?{urlencode(params)}")
        if status != 200 or result["as_of"] != AS_OF:
            raise AssertionError("주문 페이지의 HTTP 상태 또는 기준 시각이 다릅니다.")
        seen.extend((item["source"], item["order_id"]) for item in result["orders"])
        if len(result["orders"]) > limit:
            raise AssertionError("주문 페이지가 조회 한도를 넘었습니다.")
        if not result["has_more"]:
            if result["next_offset"] is not None:
                raise AssertionError("마지막 페이지에 다음 조회 위치가 남았습니다.")
            break
        if result["next_offset"] != params["offset"] + limit:
            raise AssertionError("다음 주문 페이지의 시작 위치가 다릅니다.")
        params.update(as_of=result["as_of"], offset=result["next_offset"])
    else:
        raise AssertionError("주문 목록의 마지막 페이지에 도달하지 못했습니다.")
    if len(seen) != expected_orders or len(set(seen)) != expected_orders:
        raise AssertionError("고정된 데이터의 페이지 조회에서 중복 또는 누락이 발생했습니다.")
    return {
        "status": status,
        "as_of": AS_OF,
        "limit": limit,
        "pages": page_number,
        "returned": len(seen),
        "unique_orders": len(set(seen)),
        "data_changed_between_pages": False,
    }


def check_assistant(port):
    def predict(query):
        status, reply, _ = request(port, "POST", "/v1/assistant", {"query": query, "as_of": AS_OF})
        assert status == 200 and reply["action_executed"] is False
        if reply["intent"] == "unsupported":
            assert not reply["orders"]
            for key in ("total_orders", "overdue_open_orders", "overdue_paid", "overdue_shipped"):
                assert reply[key] is None
        else:
            assert reply["total_orders"] == 120 and reply["overdue_open_orders"] == 40
            assert len(reply["orders"]) == 5
            for item in reply["orders"]:
                assert bool(item["draft"]) == (reply["intent"] == "drafts")
        return reply["intent"]

    report = evaluate(predict)
    assert report == evaluate(), "HTTP와 로컬 분류 결과가 다릅니다."
    return {
        "questions": sum(g["total"] for g in report["by_group"].values()),
        "matches_local": True,
        "errors": report["errors"],
    }


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with TemporaryDirectory(prefix="orderlens-http-") as directory:
        environment = os.environ.copy()
        environment["ORDERLENS_DATABASE_URL"] = f"sqlite:///{directory}/http.db"
        environment["ORDERLENS_API_KEY"] = "orderlens-http-smoke-key"
        upgrade_database(environment["ORDERLENS_DATABASE_URL"])
        source = Path(directory) / "retail.csv"
        with source.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerow({"InvoiceNo": "SMOKE", "StockCode": "ITEM", "Description": "fixture",
                             "Quantity": "2", "InvoiceDate": "06/01/2011 12:00",
                             "UnitPrice": "1.25", "CustomerID": "", "Country": "Germany"})
        processed = Path(directory) / "processed"
        transform_file(source, processed)
        engine = make_engine(environment["ORDERLENS_DATABASE_URL"])
        try:
            run_retail_load(engine, processed)
        finally:
            engine.dispose()
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "orderlens.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "error",
            ],
            env=environment,
            stdout=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 10
            while True:
                try:
                    status, _, has_request_id = request(port, "GET", "/health", authenticated=False)
                    if status == 200:
                        break
                except (OSError, http.client.HTTPException):
                    pass
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("HTTP 시연 서버가 준비되지 않았습니다.")
                time.sleep(0.1)
            for probe_path in ("/live", "/ready"):
                probe_status, _, _ = request(port, "GET", probe_path, authenticated=False)
                if probe_status != 200:
                    raise AssertionError(f"상태 점검 실패: {probe_path}")
            ingest_status, ingestion, _ = request(
                port, "POST", "/v1/ingestions", {"rows": generate_rows()}
            )
            metric_status, report, _ = request(port, "GET", f"/v1/metrics?as_of={AS_OF}")
            retail_path = "/v1/retail/summary?" + urlencode({
                "country": "Germany", "start_at_local": "2011-01-01T00:00:00",
                "end_at_local_exclusive": "2012-01-01T00:00:00",
            })
            retail_status, retail, _ = request(port, "GET", retail_path)
            assert retail_status == 200 and retail["line_count"] == 1
            assert retail["data_status"] == "available" and retail["loaded_source_count"] == 1
            sources_status, sources, _ = request(port, "GET", "/v1/retail/sources?limit=1")
            assert sources_status == 200 and len(sources["sources"]) == 1
            assert sources["sources"][0]["accepted_rows"] == 1
            assert request(port, "GET", "/v1/retail/sources", authenticated=False)[0] == 401
            assert retail["currency"] == "GBP" and retail["signed_line_amount"] == "2.500000"
            assert request(port, "GET", retail_path, authenticated=False)[0] == 401
            attention_status, attention, _ = request(
                port, "GET", f"/v1/orders/attention?as_of={AS_OF}&source=market_a&limit=3"
            )
            if attention_status != 200 or len(attention["orders"]) != 3:
                raise AssertionError("판매 경로별 지연 주문의 실제 HTTP 조회에 실패했습니다.")
            if any(item["source"] != "market_a" for item in attention["orders"]):
                raise AssertionError("지연 주문 목록에 다른 판매 경로가 섞였습니다.")
            unauthorized_status, _, _ = request(port, "GET", "/v1/quality", authenticated=False)
            if (ingest_status, metric_status, unauthorized_status) != (200, 200, 401):
                raise AssertionError("HTTP 상태 검증에 실패했습니다.")
            if ingestion["accepted"] != 300 or report["summary"]["total_orders"] != 120:
                raise AssertionError("실제 HTTP 지표 검증에 실패했습니다.")
            order_pages = check_order_pages(port, report["summary"]["total_orders"])
            filtered_status, filtered, _ = request(
                port,
                "GET",
                f"/v1/orders?as_of={AS_OF}&source=market_a&status=paid&limit=2",
            )
            if (
                filtered_status != 200
                or len(filtered["orders"]) != 2
                or any(
                    item["source"] != "market_a" or item["status"] != "paid"
                    for item in filtered["orders"]
                )
            ):
                raise AssertionError("주문 목록의 경로·상태 필터 검증에 실패했습니다.")
            orders_unauthorized, _, _ = request(port, "GET", "/v1/orders", authenticated=False)
            if orders_unauthorized != 401:
                raise AssertionError("주문 목록의 인증 검증에 실패했습니다.")
            answer_status, answer, _ = request(
                port,
                "POST",
                "/v1/knowledge/answer",
                {"query": "중복 적재 버전 충돌"},
            )
            abstention_status, abstention, _ = request(
                port,
                "POST",
                "/v1/knowledge/answer",
                {"query": "배송비 할인 쿠폰 정책"},
            )
            if answer_status != 200 or contract_errors(answer):
                raise AssertionError("인용 답변의 실제 HTTP 계약 검증에 실패했습니다.")
            if (
                answer["answer"] != answer["citations"][0]["quote"]
                or answer["citations"][0]["document_id"] != "duplicates"
            ):
                raise AssertionError("인용 답변과 검색 문서가 일치하지 않습니다.")
            if (
                abstention_status != 200
                or not abstention["abstained"]
                or abstention["answer"] is not None
                or abstention["citations"]
                or contract_errors(abstention)
            ):
                raise AssertionError("보류 답변에 본문 또는 인용이 남았습니다.")
            evidence = {
                "transport": "real_loopback_http_to_uvicorn",
                "database": "temporary_sqlite",
                "health": status,
                "retail_sources": {"status": sources_status, "accepted_rows": 1,
                                   "unauthenticated": 401, "has_more": sources["has_more"]},
                "retail_summary": {"status": retail_status, "result": retail,
                                   "fixture": "synthetic_csv_loaded_before_server", "unauthenticated": 401},
                "live": 200,
                "ready": 200,
                "ingest": ingest_status,
                "metrics": metric_status,
                "unauthenticated": unauthorized_status,
                "request_id_present": has_request_id,
                "accepted_versions": ingestion["accepted"],
                "orders": report["summary"]["total_orders"],
                "order_pages": order_pages,
                "assistant": check_assistant(port),
                "order_page_filter": {
                    "status": filtered_status,
                    "source": "market_a",
                    "order_status": "paid",
                    "limit": 2,
                    "returned": len(filtered["orders"]),
                    "only_requested_source_and_status": True,
                },
                "orders_unauthenticated": orders_unauthorized,
                "grounded_answer": {
                    "status": answer_status,
                    "contract_version": answer["contract_version"],
                    "answer_equals_quote": True,
                    "document_id": answer["citations"][0]["document_id"],
                    "contract_errors": [],
                },
                "grounded_answer_abstention": {
                    "status": abstention_status,
                    "reason": abstention["abstention_reason"],
                    "answer": None,
                    "citations": [],
                    "contract_errors": [],
                },
                "attention_filter": {
                    "status": attention_status,
                    "source": "market_a",
                    "limit": 3,
                    "returned": len(attention["orders"]),
                    "only_requested_source": True,
                },
            }
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    output = Path("artifacts/http_smoke.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
