"""support-assistant (Python · FastAPI) — Spring 완성본과 같은 문의 서비스에 AI 를 step 별로 붙인다.

배우는 것: FastAPI 앱 조립 (라우터 = @RestController, 예외 핸들러 = @RestControllerAdvice,
           lifespan = ApplicationRunner, Depends = 생성자 주입)
실행 (이 폴더 = 09-backend-integration/python/support-assistant 에서):
    conda activate ai-basic
    uvicorn app.main:app --port 8092
    → http://localhost:8092/docs (Swagger UI 가 기본으로 붙는다)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.assistant.classify import repository as classification_repository
from app.assistant.router import router as assistant_router
from app.common.errors import register_exception_handlers
from app.dependencies import get_database, get_llm_client
from app.ticket import repository as ticket_repository
from app.ticket.router import router as ticket_router

# threadName 을 찍어서 "어느 스레드에서 돌았나" 를 본다 (def 핸들러 = 스레드 풀 = AnyIO worker thread)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(threadName)s] %(name)s - %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 시작: 스키마·테이블 생성 + 샘플 문의 (Spring: ddl-auto=update + TicketDataInitializer)
    with get_database().connection() as conn:
        ticket_repository.init_schema(conn)          # step00 (기존 서비스)
        classification_repository.init_schema(conn) # step03 (옆 테이블)
    yield
    # 종료: LLM HTTP 클라이언트 연결 정리
    get_llm_client().close()


app = FastAPI(title="support-assistant (Python)", lifespan=lifespan)
register_exception_handlers(app)
app.include_router(ticket_router)      # step00: 기존 서비스
app.include_router(assistant_router)   # step01~: AI 기능 (옆에 붙임)
