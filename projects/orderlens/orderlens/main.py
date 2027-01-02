import hmac
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from importlib.resources import files
from time import perf_counter
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Security
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.security import APIKeyHeader
from pydantic import AwareDatetime, NaiveDatetime
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from orderlens import __version__
from orderlens.analytics import attention_orders, metrics, order_page, quality_summary
from orderlens.assistant import AssistantReply, AssistantRequest, answer
from orderlens.config import Settings
from orderlens.db import make_engine
from orderlens.grounded_answer import ExtractiveGroundedAnswerer
from orderlens.health import readiness
from orderlens.ingestion import ingest, run_summary
from orderlens.migrations import require_current_schema
from orderlens.models import IngestionRun
from orderlens.order_csv import MAX_BYTES, CsvError, preview_csv
from orderlens.retail_analytics import (
    RetailQueryError,
    RetailSummary,
    retail_sources,
    retail_summary,
)
from orderlens.retrieval import BM25Index
from orderlens.retrieval_policy import BM25AbstentionPolicy
from orderlens.schemas import (
    GroundedAnswerRequest,
    GroundedAnswerResponse,
    IngestRequest,
    OrderPage,
    OrderSource,
    OrderStatus,
    SearchRequest,
)

logger = logging.getLogger("orderlens")
key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_session(request: Request):
    with Session(request.app.state.engine) as session:
        yield session


Db = Annotated[Session, Depends(get_session)]


def require_api_key(
    request: Request, key: Annotated[str | None, Security(key_header)] = None
) -> Literal["writer", "reader"]:
    settings = request.app.state.settings
    if key and len(request.headers.getlist("X-API-Key")) == 1:
        if hmac.compare_digest(key.encode(), settings.api_key.encode()):
            return "writer"
        reader = settings.read_only_api_key
        if reader and hmac.compare_digest(key.encode(), reader.encode()):
            return "reader"
    raise HTTPException(status_code=401, detail="유효한 X-API-Key가 필요합니다.")


def require_ingestion(role: Annotated[str, Depends(require_api_key)]):
    if role != "writer":
        raise HTTPException(status_code=403, detail="주문 적재 권한이 필요합니다.")


async def read_csv(request: Request) -> bytes:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "text/csv":
        raise HTTPException(415, "text/csv 형식으로 보내세요.")
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "파일 크기는 256 KiB 이하여야 합니다.")
        content.extend(chunk)
    return bytes(content)


def utc(value):
    return value.astimezone(timezone.utc) if value else datetime.now(timezone.utc)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        engine = make_engine(settings.database_url)
        try:
            app.state.schema_revision = require_current_schema(engine)
            app.state.engine = engine
            knowledge = json.loads(
                files("orderlens.data").joinpath("knowledge.json").read_text("utf-8")
            )
            app.state.search = BM25Index(knowledge)
            app.state.search_policy = BM25AbstentionPolicy()
            app.state.answerer = ExtractiveGroundedAnswerer(
                app.state.search, app.state.search_policy
            )
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="OrderLens 주문 운영 API",
        version=__version__,
        lifespan=lifespan,
        description="주문 데이터 검증, 버전 중복 방지, 운영 지표, 업무 문서 검색을 제공하는 학습용 API.",
    )
    app.state.settings = settings

    @app.middleware("http")
    async def request_metadata(request, call_next):
        request_id = str(uuid4())
        started = perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = f"app;dur={(perf_counter() - started) * 1000:.2f}"
        # API 키와 입력 본문은 로그에 기록하지 않습니다.
        logger.info(
            "request_id=%s method=%s path=%s status=%s",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
        )
        return response

    @app.exception_handler(OperationalError)
    async def database_unavailable(_request, _error):
        return JSONResponse(
            status_code=503, content={"detail": "데이터베이스를 사용할 수 없습니다."}
        )

    @app.get("/health", tags=["health"])
    def health(session: Db):
        session.execute(text("SELECT 1"))
        return {"status": "ok", "version": __version__}

    @app.get("/live", tags=["health"])
    def live():
        return {"status": "ok", "version": __version__}

    @app.get("/ready", tags=["health"])
    def ready(request: Request):
        result = readiness(request.app.state.engine, request.app.state.schema_revision)
        return JSONResponse(status_code=200 if result["status"] == "ready" else 503,
                            content=result)

    router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])

    @router.get("/retail/sources", tags=["retail"])
    def get_retail_sources(
        session: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ):
        return retail_sources(session, limit, offset)

    @router.get("/retail/summary", tags=["retail"], response_model=RetailSummary)
    def get_retail_summary(
        session: Db,
        country: Annotated[str, Query(min_length=1, max_length=120)],
        start_at_local: NaiveDatetime,
        end_at_local_exclusive: NaiveDatetime,
    ):
        """취소 행 제외, 원천 지역 시각 [시작, 종료), GBP 금액은 문자열로 반환합니다."""
        try:
            return retail_summary(session, country, start_at_local, end_at_local_exclusive)
        except RetailQueryError as error:
            raise HTTPException(422, str(error)) from error

    @router.post(
        "/ingestions/preview", tags=["ingestion"], dependencies=[Depends(require_ingestion)],
        openapi_extra={"requestBody": {"required": True, "content": {
            "text/csv": {"schema": {"type": "string", "format": "binary"}}
        }}},
    )
    def preview_orders(session: Db, response: Response, content: Annotated[bytes, Depends(read_csv)]):
        """주문 버전과 오류를 미리 확인합니다. 주문과 처리 이력을 저장하지 않습니다."""
        response.headers["Cache-Control"] = "no-store"
        try:
            return preview_csv(session, content)
        except CsvError as exc:
            raise HTTPException(422, str(exc)) from exc

    @router.post(
        "/ingestions", tags=["ingestion"], dependencies=[Depends(require_ingestion)],
        responses={401: {"description": "인증 실패"}, 403: {"description": "적재 권한 없음"}},
    )
    def ingest_orders(
        payload: IngestRequest, session: Db,
        include_outcomes: bool = Query(False, description="요청한 행 순서대로 처리 결과 포함"),
    ):
        """선택한 경우 저장 응답에만 outcomes를 추가합니다. 이력 조회에는 요약만 남습니다."""
        return ingest(session, payload.rows, include_outcomes=include_outcomes)

    @router.get("/runs/{run_id}", tags=["ingestion"])
    def get_run(run_id: UUID, session: Db):
        run = session.scalar(select(IngestionRun).where(IngestionRun.id == str(run_id)))
        if run is None:
            raise HTTPException(404, "처리 이력을 찾을 수 없습니다.")
        return run_summary(session, run)

    @router.get("/quality", tags=["ingestion"])
    def quality(session: Db):
        return quality_summary(session)

    @router.get("/metrics", tags=["analytics"])
    def get_metrics(
        session: Db,
        as_of: AwareDatetime | None = None,
        start_at: AwareDatetime | None = None,
        end_at: AwareDatetime | None = None,
    ):
        if start_at and end_at and start_at >= end_at:
            raise HTTPException(422, "start_at은 end_at보다 빨라야 합니다.")
        return metrics(
            session,
            utc(as_of),
            utc(start_at) if start_at else None,
            utc(end_at) if end_at else None,
        )

    @router.get("/orders", tags=["analytics"], response_model=OrderPage)
    def get_orders(
        session: Db,
        as_of: AwareDatetime | None = None,
        source: OrderSource | None = None,
        status: OrderStatus | None = None,
        limit: int = Query(20, ge=1, le=100),
        offset: int = Query(0, ge=0, le=9_223_372_036_854_775_807),
    ):
        return order_page(
            session, utc(as_of), source=source, status=status, limit=limit, offset=offset
        )

    @router.get("/orders/attention", tags=["analytics"])
    def get_attention(
        session: Db,
        as_of: AwareDatetime | None = None,
        limit: int = Query(20, ge=1, le=100),
        source: OrderSource | None = None,
    ):
        return {"orders": attention_orders(session, utc(as_of), limit, source)}

    @router.post("/knowledge/search", tags=["knowledge"])
    def search_knowledge(payload: SearchRequest, request: Request):
        decision = request.app.state.search_policy.search(
            request.app.state.search, payload.query, payload.top_k
        )
        return {
            "mode": "retrieval_only_with_abstention",
            "score_is_probability": False,
            **decision.as_dict(),
        }

    @router.post(
        "/knowledge/answer", tags=["knowledge"], response_model=GroundedAnswerResponse
    )
    def answer_knowledge(payload: GroundedAnswerRequest, request: Request):
        return request.app.state.answerer.answer(payload.query).as_dict()

    @app.get("/order-import", response_class=HTMLResponse, include_in_schema=False)
    def import_page(request: Request):
        if getattr(request.app.state, "synthetic_demo", False):
            raise HTTPException(404)
        return local_page(files("orderlens.data").joinpath("order_import.html").read_text("utf-8"))

    @app.get("/assistant", response_class=HTMLResponse, include_in_schema=False)
    def assistant_page(request: Request):
        shell = files("orderlens.data").joinpath("assistant.html").read_text("utf-8")
        if getattr(request.app.state, "synthetic_demo", False):
            shell = shell.replace(
                'data-demo="false"', 'data-demo="true" data-reader="orderlens-synthetic-reader"'
            )
        return local_page(shell)

    def local_page(shell):
        return HTMLResponse(shell, headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
                                       "style-src 'unsafe-inline'; connect-src 'self'; "
                                       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        })

    @router.post("/assistant", tags=["assistant"], response_model=AssistantReply)
    def seller_assistant(payload: AssistantRequest, session: Db, response: Response):
        """기준 시각의 주문 요약, 지연 우선순위, 미발송 안내 초안만 반환합니다."""
        response.headers["Cache-Control"] = "no-store"
        return answer(session, payload, utc(payload.as_of))

    @router.get("/brief", tags=["analytics"])
    def brief(request: Request, session: Db, as_of: AwareDatetime | None = None):
        moment = utc(as_of)
        report = metrics(session, moment)
        counts = report["summary"]
        return {
            "mode": "rules_based_no_llm",
            "as_of": moment.isoformat(),
            "text": f"전체 {counts['total_orders']}건 중 배송 예정 시각을 넘긴 미완료 주문은 "
            f"{counts['overdue_open_orders']}건입니다. 주문 상태와 배송 이력을 확인해 주세요.",
            "metrics": counts,
            "evidence": request.app.state.search_policy.search(
                request.app.state.search, "배송 지연 미완료 주문", 1
            ).matches,
            "action_executed": False,
        }

    app.include_router(router)
    return app


app = create_app()
