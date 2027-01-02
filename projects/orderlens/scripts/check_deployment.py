"""격리한 Docker Compose 프로젝트에 합성 주문을 넣고 재배포 전후를 확인합니다."""

import http.client
import json
import os
import secrets
import subprocess
from pathlib import Path

from scripts.generate_demo import AS_OF, generate_rows

ROOT = Path(__file__).resolve().parents[1]


def request(port, method, path, expected, key=None, payload=None):
    csv_file = isinstance(payload, bytes)
    headers = {"Content-Type": "text/csv" if csv_file else "application/json"}
    body = payload if csv_file or payload is None else json.dumps(payload)
    if key is not None:
        headers["X-API-Key"] = key
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        client.request(method, path, body, headers)
        response = client.getresponse()
        if response.status != expected:
            raise AssertionError(f"{method} {path} expected {expected}, got {response.status}")
        return json.loads(response.read())
    finally:
        client.close()


def mixed_sample():
    # 앞선 승인 검사와 주문 번호가 겹치지 않게 합니다.
    sample = (ROOT / "data/orders_sample.csv").read_bytes().replace(b"0007", b"0017")
    return sample + sample.splitlines()[1].replace(b"0017", b"0018") + b"\n"


def insert_before_approval(port, writer, sample):
    preview = request(port, "POST", "/v1/ingestions/preview", 200, writer, sample)
    new = [item for item in preview["items"] if item["verdict"] == "new"]
    assert [item["number"] for item in new] == [1, 3, 4]
    rows = [item["order"] for item in new]
    other = [{**rows[1], "amount_krw": 9200}, rows[2]]
    assert request(port, "POST", "/v1/ingestions", 200, writer, {"rows": other})["accepted"] == 2
    return rows


def check_csv(port, reader, writer):
    path = "/v1/ingestions/preview"
    sample = (ROOT / "data/orders_sample.csv").read_bytes()
    before = request(port, "GET", "/v1/quality", 200, reader)
    request(port, "POST", path, 401, "wrong", sample)
    request(port, "POST", path, 403, reader, sample)
    preview = request(port, "POST", path, 200, writer, sample)
    assert preview["counts"] == dict(new=2, duplicate=1, conflict=0, invalid=0)
    assert request(port, "GET", "/v1/quality", 200, reader) == before
    rows = [r["order"] for r in preview["items"] if r["verdict"] == "new"]
    assert request(port, "POST", "/v1/ingestions", 200, writer, {"rows": rows})["accepted"] == 2
    assert request(port, "POST", path, 200, writer, sample)["counts"]["duplicate"] == 3
    print("CSV OK: 401, 403, no run on preview, 2 inserted, 3 duplicates after approval")

    sample = mixed_sample()
    rows = insert_before_approval(port, writer, sample)
    url = "/v1/ingestions?include_outcomes=true"
    request(port, "POST", url, 403, reader, {"rows": rows})
    result = request(port, "POST", url, 200, writer, {"rows": rows})
    assert result["outcomes"] == ["accepted", "revision_conflict", "duplicate"]
    assert result["errors"][0]["row_number"] == 2
    stored = sample.replace(b"15000", b"9200")
    assert request(port, "POST", path, 200, writer, stored)["counts"]["duplicate"] == 4
    print("CSV outcomes OK: inserted 1, conflict 3 kept 9200, duplicate 4")


def main():
    project = "orderlens-check-" + secrets.token_hex(8)
    writer, reader = secrets.token_hex(24), secrets.token_hex(24)
    env = {
        **os.environ,
        "ORDERLENS_API_KEY": writer,
        "ORDERLENS_READ_ONLY_API_KEY": reader,
        "ORDERLENS_DB_PASSWORD": secrets.token_hex(24),
        "ORDERLENS_HOST_PORT": "0",
    }
    prefix = ["docker", "compose", "-p", project, "-f", "compose.yml", "--env-file", os.devnull]

    def compose(*args, capture=False):
        return subprocess.run(
            [*prefix, *args],
            cwd=ROOT,
            env=env,
            text=True,
            check=True,
            stdout=subprocess.PIPE if capture else None,
            timeout=360,
        ).stdout

    def start(*options):
        compose("up", "-d", "--wait", "--wait-timeout", "120", *options)
        address = compose("port", "api", "8000", capture=True).strip()
        host, port = address.rsplit(":", 1)
        assert host == "127.0.0.1"
        assert request(int(port), "GET", "/ready", 200)["status"] == "ready"
        return int(port)

    metrics = f"/v1/metrics?as_of={AS_OF}"
    payload = {"rows": generate_rows()}
    try:
        port = start("--build")
        assert request(port, "GET", metrics, 200, reader)["summary"]["total_orders"] == 0
        request(port, "GET", metrics, 401)
        request(port, "GET", metrics, 401, "wrong")
        request(port, "POST", "/v1/ingestions", 403, reader, payload)
        assert request(port, "GET", "/v1/quality", 200, reader)["runs"] == 0
        result = request(port, "POST", "/v1/ingestions", 200, writer, payload)
        assert result["accepted"] == 300
        before = request(port, "GET", metrics, 200, reader)
        assert before["summary"]["total_orders"] == 120
        assert before["summary"]["overdue_open_orders"] == 40
        query = {"query": "지연 안내 초안 써줘", "as_of": AS_OF, "limit": 2}
        request(port, "POST", "/v1/assistant", 401, payload=query)
        assistant = request(port, "POST", "/v1/assistant", 200, reader, query)
        assert assistant["overdue_open_orders"] == 40 and not assistant["action_executed"]
        assert len(assistant["orders"]) == 2 and all(r["draft"] for r in assistant["orders"])
        for question in ("최근 한 달 배송 지연", "가람 고객 주문 요약", "주문 요약과 안내문"):
            reply = request(port, "POST", "/v1/assistant", 200, reader, {**query, "query": question})
            assert reply["intent"] == "unsupported"
            assert not reply["orders"] and reply["total_orders"] is None
        print("scope OK: period, individual and mixed requests returned no orders")
        print("roles OK: invalid 401, read-only ingestion 403, writer 200, 120 orders / 40 late")
        # 볼륨만 남기고 DB·마이그레이션·API 컨테이너를 새로 만듭니다.
        compose("down")
        port = start("--no-build")
        assert request(port, "GET", metrics, 200, reader) == before
        request(port, "POST", "/v1/ingestions", 403, reader, payload)
        assert request(port, "POST", "/v1/assistant", 200, reader, query) == assistant
        print("assistant OK: read-only, 40 late, same two unsent drafts after redeploy")
        replay = request(port, "POST", "/v1/ingestions", 200, writer, payload)
        assert replay["accepted"] == 0
        assert request(port, "GET", metrics, 200, reader) == before
        print("redeploy OK: ready, same metrics, read-only still enforced, replay inserted 0")
        check_csv(port, reader, writer)
    finally:
        # 외부 프로젝트명이나 기존 볼륨 이름은 인자로 받지 않습니다.
        compose("down", "--volumes", "--rmi", "local")
        for resource in ("container", "volume", "network"):
            remaining = subprocess.check_output(
                [
                    "docker",
                    resource,
                    "ls",
                    "-q",
                    "--filter",
                    f"label=com.docker.compose.project={project}",
                    *(["-a"] if resource == "container" else []),
                ],
                text=True,
                timeout=20,
            )
            if remaining.strip():
                raise AssertionError(f"격리한 프로젝트의 {resource} 정리에 실패했습니다.")
        print("cleanup OK: no project containers, networks or volumes")


if __name__ == "__main__":
    main()
