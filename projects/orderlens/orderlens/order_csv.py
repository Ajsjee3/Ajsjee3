"""주문 CSV를 검사합니다. 저장은 승인 후 기존 JSON 적재 API가 담당합니다."""

import csv
import io
import re
from collections import Counter

from pydantic import ValidationError
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from orderlens.ingestion import fingerprint
from orderlens.models import OrderSnapshot
from orderlens.schemas import OrderInput

COLUMNS = {
    "판매경로": "source",
    "주문번호": "order_id",
    "버전": "revision",
    "주문시각": "placed_at",
    "갱신시각": "updated_at",
    "배송예정시각": "promised_by",
    "배송완료시각": "delivered_at",
    "상태": "status",
    "금액원": "amount_krw",
}
LABELS = {value: key for key, value in COLUMNS.items()}
MAX_BYTES = 256 * 1024


class CsvError(ValueError):
    """입력값을 포함하지 않는 파일 형식 오류입니다."""


def parse_csv(content: bytes):
    try:
        stream = io.StringIO(content.decode("utf-8-sig"), newline="")
        reader = csv.reader(stream, strict=True)
        header = [name.strip() for name in next(reader, [])]
        fields = [COLUMNS.get(name, name) for name in header]
        if len(fields) != len(COLUMNS) or set(fields) != LABELS.keys():
            raise CsvError("예제의 아홉 열을 한 번씩만 사용하세요. 추가 열은 허용하지 않습니다.")
        rows = []
        for values in reader:
            if len(rows) >= 500:
                raise CsvError("한 파일에 주문을 500행까지 넣을 수 있습니다.")
            if len(values) != len(fields):
                raise CsvError(f"데이터 {len(rows) + 1}행의 열 개수를 확인하세요.")
            row = dict(zip(fields, values, strict=True))
            # 주문번호는 앞자리 0을 보존합니다. 정수로 바꿀 수 없는 값은 모델에서 거부합니다.
            for key in ("revision", "amount_krw"):
                if re.fullmatch(r"[0-9]{1,13}", row[key]):
                    row[key] = int(row[key])
            if row["delivered_at"] == "":
                row["delivered_at"] = None
            rows.append(row)
    except (UnicodeDecodeError, csv.Error) as error:
        raise CsvError("UTF-8 인코딩과 CSV 따옴표를 확인하세요.") from error
    if not rows:
        raise CsvError("헤더 아래에 주문을 한 행 이상 넣어 주세요.")
    return dict(zip(header, fields, strict=True)), rows


def validate(row):
    # 날짜처럼 해석될 수 있는 숫자 문자열도 주문 파일에서는 허용하지 않습니다.
    for field in ("placed_at", "updated_at", "promised_by", "delivered_at"):
        if row[field] is not None and not re.match(r"^\d{4}-\d{2}-\d{2}T", row[field]):
            return None, LABELS[field] + " 형식 확인"
    try:
        return OrderInput.model_validate(row), ""
    except ValidationError as error:
        first = error.errors(include_input=False, include_url=False)[0]
        if not first["loc"]:
            return None, "시각 순서와 배송완료 상태 확인"
        return None, LABELS[first["loc"][0]] + " 값 확인"
    except OverflowError:
        return None, "시각 범위 확인"


def preview_csv(session: Session, content: bytes) -> dict:
    mapping, rows = parse_csv(content)
    checked = [validate(row) for row in rows]
    keys = [(r.source, r.order_id, r.revision) for r, _ in checked if r]
    # 한 번의 SELECT로 기존 버전을 읽고 파일 내 최초 등장도 같은 기준으로 비교합니다.
    table = OrderSnapshot
    key = (table.source, table.order_id, table.revision)
    query = select(*key, table.fingerprint).where(tuple_(*key).in_(keys))
    seen = {(s, oid, rev): digest for s, oid, rev, digest in session.execute(query)}
    items = []
    counts = Counter(new=0, duplicate=0, conflict=0, invalid=0)
    for number, (record, reason) in enumerate(checked, 1):
        verdict = "invalid"
        if record:
            identity = (record.source, record.order_id, record.revision)
            digest = fingerprint(record)
            if identity not in seen:
                seen[identity] = digest
                verdict = "new"
            elif seen[identity] == digest:
                verdict = "duplicate"
            else:
                verdict = "conflict"
                reason = "같은 경로·주문번호·버전에 서로 다른 내용"
        counts[verdict] += 1
        items.append({"number": number, "verdict": verdict, "reason": reason, "order": record})
    return {"mapping": mapping, "counts": counts, "items": items}
