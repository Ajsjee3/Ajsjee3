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
        "주문이 모두 몇 건인지 알려줘",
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
        "늦은 주문이 몇 건인가요",
        "먼저 확인할 주문 알려줘",
        "배송이 늦는 주문 보여줘",
        "지연 주문 몇 건인지 알려줘",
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
        "고객에게 사과문 작성해 주세요",
        "배송 안내 문안 써줘",
    ),
}

# 이름과 기간을 모두 열거할 수 없어, 한 업무로 해석할 수 있는 표현만 통과시킵니다.
# 공백을 없앤 뒤에도 '예정일 지난 주문'과 '지난 주 주문'을 구분합니다.
KNOWN_PART = re.compile(
    r"^안녕하세요|우리매장|우리쇼핑몰|매장|쇼핑몰|가게|오늘|지금까지의?|지금|현재|누적|전체|모든|모두|총|"
    r"예정(?:일|시각|시간)?(?:이|을)?지난|지연된|지연중인|늦어진|늦었어|늦은|늦는|밀린|"
    r"(?:주문|배송|지연|목록|내역|상황|현황|상태|건수|몇건|건|안내문구|안내문자|안내문안|안내문|안내|초안|문자|"
    r"메시지|문구|문안|사과문)(?:에대한|을|를|은|는|이|의|중|부터)?|"
    r"고객에게|고객께|고객|분께|"
    r"어떤|뭐부터|먼저|처리할|확인해야|확인할|확인|할일|운영|브리핑|요약|정리|"
    r"보낼|뭐라고|답할까|하지|작성|만들어|써|알려|보여|찾아|부탁|좀|"
    r"드립니다|드려요|있나요|있어|해주세요|해줘|주세요|줄래|줘|할까요|할까|까|해야|해|인가요|인지|야|지|요"
)
DRAFT = re.compile("초안|안내|문자|문구|문안|메시지|사과문|뭐라고")
DELAY = re.compile("지연|늦|예정|먼저|부터|확인할|확인해야|밀린")


def requested_task(text: str) -> str:
    if KNOWN_PART.sub("", text):
        return "unsupported"
    # '배송 지연 안내문'은 한 업무지만 목록이나 집계까지 함께 요청하면 보류합니다.
    if DRAFT.search(text):
        if re.search("목록|내역|현황|상황|요약|브리핑|건수|몇건|찾아", text):
            return "unsupported"
        return "drafts"
    if "고객" in text:
        return "unsupported"
    if DELAY.search(text):
        if re.search("요약|브리핑|주문현황|주문상황", text):
            return "unsupported"
        return "delays"
    return "overview"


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
    task = requested_task(text)
    if task == "unsupported":
        return "unsupported"
    question = vector(features(text))
    scores = dict.fromkeys(EXAMPLES, 0.0)
    for label, neighbor in NEIGHBORS:
        score = sum(value * neighbor.get(word, 0.0) for word, value in question.items())
        scores[label] = max(scores[label], score)
    best, runner_up, _ = sorted(scores, key=scores.get, reverse=True)
    if scores[best] < 0.28 or scores[best] - scores[runner_up] < 0.045:
        return "unsupported"
    # 명시된 요청과 가장 가까운 예문의 업무가 다르면 다른 결과를 대신 보여주지 않습니다.
    return best if best == task else "unsupported"
