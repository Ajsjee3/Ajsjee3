"""고정 합성 질문을 로컬 분류기로 평가합니다. 실제 요청은 읽지 않습니다."""

import json
from pathlib import Path

from orderlens.intents import EXAMPLES, classify, normalize

QUESTIONS = Path(__file__).resolve().parents[1] / "tests/fixtures/assistant_questions.json"
UNSUPPORTED = {"period", "individual", "mixed"}


def evaluate(predict=classify):
    groups = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if groups.keys() != EXAMPLES.keys() | UNSUPPORTED:
        raise ValueError("평가 범주가 다릅니다.")
    seen = {normalize(q) for examples in EXAMPLES.values() for q in examples}
    failures = []
    correct = {}
    for group, questions in groups.items():
        expected = "unsupported" if group in UNSUPPORTED else group
        hits = 0
        for query in questions:
            key = normalize(query)
            if not key or key in seen:
                raise ValueError(f"빈 질문 또는 예문·평가 질문 중복: {query}")
            seen.add(key)
            actual = predict(query)
            if actual == expected:
                hits += 1
                continue
            if expected == "unsupported":
                error = "false_accept"
            elif actual == "unsupported":
                error = "false_reject"
            else:
                error = "wrong_intent"
            failures.append(dict(group=group, query=query, actual=actual, error=error))
        correct[group] = {"correct": hits, "total": len(questions)}
    return {
        "by_group": correct,
        "errors": {
            kind: sum(row["error"] == kind for row in failures)
            for kind in ("false_accept", "false_reject", "wrong_intent")
        },
        "failures": failures,
    }


def main():
    report = evaluate()
    path = Path("artifacts/assistant_evaluation.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("assistant:", report["by_group"], report["errors"])


if __name__ == "__main__":
    main()
