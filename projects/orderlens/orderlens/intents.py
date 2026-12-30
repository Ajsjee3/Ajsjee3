"""한국어 예문과의 문자 2·3그램 TF-IDF 코사인 유사도로 가장 가까운 의도를 고릅니다."""

import math
import re
import unicodedata
from collections import Counter

EXAMPLES = {
    "overview": (
        "주문 현황 요약해 줘",
        "오늘 주문 상황 알려줘",
        "주문 몇 건이야",
        "지금 주문 현황",
        "전체 주문 건수",
        "쇼핑몰 운영 브리핑",
        "오늘 할 일 요약",
        "주문 요약",
        "주문이 몇 건인가요",
    ),
    "delays": (
        "배송 지연 주문 보여줘",
        "늦은 주문 찾아줘",
        "배송이 늦어진 주문은",
        "어떤 주문부터 확인해야 해",
        "오늘 뭐부터 확인해야 해",
        "배송 지연 몇 건이야",
        "배송 예정일 지난 주문",
        "지연된 주문 목록",
        "먼저 처리할 주문",
        "배송 지연",
        "늦은 배송 내역",
        "오늘 확인할 주문",
        "배송이 늦은 건 찾아 줘",
    ),
    "drafts": (
        "지연 안내 초안 써줘",
        "고객에게 보낼 지연 안내문 작성해 줘",
        "배송 지연 문자 초안",
        "배송이 늦은 고객에게 뭐라고 답할까",
        "고객 안내 문구",
        "고객에게 보낼 문자 써줘",
        "배송 지연 사과문 만들어 줘",
        "안내 메시지 작성",
        "지연 안내문",
        "배송 지연 문구 작성해줘",
        "지연 안내를 써줘",
    ),
}
# 지원하지 않는 조치와 범위를 분류 전에 걸러냅니다. 실제 도구는 조회만 가능합니다.
OUT_OF_SCOPE = re.compile(
    r"환불|취소|반품|보내|발송|전송|연락해|결제해|삭제|변경|수정|처리해|매출|수익|재고|"
    r"쿠폰|할인|배송비|지연율|지연률|언제|도착일|어제|지난주(?!문)|이번주(?!문)|지난달|이번달|"
    r"내일|원인|사유|이유|왜|몇시|마켓|자사몰|[a-z0-9]|우리집|내주문|제주문|개인주문|"
    r"주문번호|연락처|전화번호|주소|고객명|수취인|님주문|오늘접수|오늘들어온"
)


def features(text):
    return Counter(text[i : i + size] for size in (2, 3) for i in range(len(text) - size + 1))


def normalize(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


TRAIN = [(label, features(normalize(q))) for label, qs in EXAMPLES.items() for q in qs]
FREQUENCY = Counter(token for _, counts in TRAIN for token in counts)


def vector(counts):
    weights = {
        token: count * (1 + math.log((1 + len(TRAIN)) / (1 + FREQUENCY[token])))
        for token, count in counts.items()
    }
    norm = math.sqrt(sum(value**2 for value in weights.values()))
    return {token: value / norm for token, value in weights.items()}


NEIGHBORS = [(label, vector(counts)) for label, counts in TRAIN]


def classify(query: str) -> str:
    text = normalize(query)
    if OUT_OF_SCOPE.search(text):
        return "unsupported"
    question = vector(features(text))
    scores = dict.fromkeys(EXAMPLES, 0.0)
    for label, neighbor in NEIGHBORS:
        score = sum(value * neighbor.get(word, 0.0) for word, value in question.items())
        scores[label] = max(scores[label], score)
    best, runner_up, _ = sorted(scores, key=scores.get, reverse=True)
    if scores[best] < 0.28 or scores[best] - scores[runner_up] < 0.045:
        return "unsupported"
    # 주문 조회만 요청한 질문을 지연 목록으로 바꾸지 않습니다.
    if best == "delays" and not re.search("지연|늦|기한|예정|먼저|부터|확인|밀린", text):
        return "unsupported"
    # 지연이라는 단어만 비슷한 문장을 안내문 요청으로 해석하지 않습니다.
    if best == "drafts" and not re.search("초안|안내|문자|문구|메시지|사과문|뭐라고", text):
        return "unsupported"
    return best
