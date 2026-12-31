"""판매자 질문을 분류한 뒤 같은 SQL 결과에서 요약과 검토할 주문을 만듭니다."""

from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, StrictInt
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from orderlens.analytics import latest_orders, overdue_open
from orderlens.intents import classify
from orderlens.schemas import KnowledgeQuery, OrderSource


class AssistantRequest(KnowledgeQuery):
    as_of: AwareDatetime | None = None
    source: OrderSource | None = None
    limit: StrictInt = Field(default=5, ge=1, le=100)


class ReviewItem(BaseModel):
    source: OrderSource
    order_id: str
    revision: int
    status: Literal["paid", "shipped"]
    promised_by: AwareDatetime
    overdue_minutes: int
    check: str
    draft: str | None


class AssistantReply(BaseModel):
    mode: Literal["local_tfidf_1nn"] = "local_tfidf_1nn"
    intent: Literal["overview", "delays", "drafts", "unsupported"]
    as_of: AwareDatetime
    source: OrderSource | None
    message: str
    total_orders: int | None = None
    overdue_open_orders: int | None = None
    overdue_paid: int | None = None
    overdue_shipped: int | None = None
    orders: list[ReviewItem] = Field(default_factory=list)
    action_executed: Literal[False] = False


def worklist(session, as_of, source, limit):
    c = latest_orders(as_of).c
    late = overdue_open(c, as_of)
    # 개수와 목록이 서로 다른 DB 상태를 보지 않게 한 문장으로 조회합니다.
    # 윈도 집계는 경로 필터 이후, 표시 개수 제한 이전에 적용됩니다.
    statement = select(
        c.source,
        c.order_id,
        c.revision,
        c.status,
        c.promised_by,
        late.label("late"),
        func.count().over().label("total"),
        func.count().filter(late & (c.status == "paid")).over().label("paid"),
        func.count().filter(late & (c.status == "shipped")).over().label("shipped"),
    )
    if source is not None:
        statement = statement.where(c.source == source)
    statement = statement.order_by(
        case((late, 0), else_=1), c.promised_by, c.source, c.order_id
    ).limit(limit)
    return session.execute(statement).all()


def review_item(row, as_of, with_draft):
    if row.status == "paid":
        check = "최근 상태는 결제 완료입니다. 출고 여부와 운송장 등록을 확인하세요."
        follow_up = "출고 여부를 확인한 뒤 진행 상황을 다시 안내드리겠습니다."
    else:
        check = "배송 중으로 기록돼 있습니다. 운송장 조회 후 마지막 이동 시각을 확인하세요."
        follow_up = "배송사 이동 내역을 확인한 뒤 진행 상황을 다시 안내드리겠습니다."
    return ReviewItem(
        source=row.source,
        order_id=row.order_id,
        revision=row.revision,
        status=row.status,
        promised_by=row.promised_by,
        overdue_minutes=int((as_of - row.promised_by).total_seconds() // 60),
        check=check,
        draft=("안녕하세요. 배송 예정 시간이 지나 기다리시게 해 죄송합니다. " + follow_up)
        if with_draft
        else None,
    )


def answer(session: Session, payload: AssistantRequest, as_of: datetime) -> AssistantReply:
    intent = classify(payload.query)
    common = dict(intent=intent, as_of=as_of, source=payload.source)
    if intent == "unsupported":
        return AssistantReply(
            **common,
            message="기간별·개인별 조회는 지원하지 않습니다. 매장의 누적 주문을 기준으로 "
            "주문 요약, 배송 지연 목록, 지연 안내 초안 중 하나를 요청해 주세요. "
            "판매 경로는 필터에서 선택하세요. 주문 변경이나 발송은 할 수 없습니다.",
        )
    rows = worklist(session, as_of, payload.source, payload.limit)
    total, paid, shipped = (rows[0].total, rows[0].paid, rows[0].shipped) if rows else (0, 0, 0)
    late = paid + shipped
    items = [review_item(r, as_of, intent == "drafts") for r in rows if r.late]
    if not total:
        message = "선택한 조건에 저장된 주문이 없습니다. 기준 시각과 판매 경로를 확인하세요."
    elif not late:
        message = f"주문 {total:,}건 중 배송 예정 시각을 넘긴 미완료 주문은 없습니다."
    elif intent == "drafts":
        message = f"지연 {late:,}건 중 {len(items)}건의 초안을 준비했습니다. 발송 전 실제 배송 이력을 확인하세요."
    elif intent == "delays":
        message = f"지연 {late:,}건 중 배송 예정 시각이 가장 많이 지난 주문부터 {len(items)}건을 표시합니다."
    else:
        message = f"전체 {total:,}건 중 {late:,}건이 지연됐습니다. 출고 여부 {paid:,}건과 배송 이력 {shipped:,}건을 확인하세요."
    return AssistantReply(
        **common,
        message=message,
        total_orders=total,
        overdue_open_orders=late,
        overdue_paid=paid,
        overdue_shipped=shipped,
        orders=items,
    )
