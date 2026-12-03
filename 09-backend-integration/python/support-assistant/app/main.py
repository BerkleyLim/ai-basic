"""support-assistant (Python · FastAPI) — Spring 완성본과 같은 문의 서비스에 AI 를 step 별로 붙인다.

배우는 것: FastAPI 앱 조립 (라우터 = @RestController, 예외 핸들러 = @RestControllerAdvice,
           lifespan = ApplicationRunner, Depends = 생성자 주입)
step05: 같은 앱·같은 포트에 MCP 서버 (Streamable HTTP, POST /mcp) 를 붙인다
step06: 문서 등록 (/documents) — 청킹 → 임베딩 → pgvector
step07: 문서 검색 기반 초안 + 출처 (하이브리드 검색, 권한 필터는 SQL, 출처는 백엔드) + GET /documents/search
step08: 가드레일 (입력 마스킹·인젝션 표시, 관련성 문턱, 출력 검사 → needsReview) + 평가셋 실행기 (python -m eval.run_eval)
step09: 운영 — GET /metrics (Prometheus), /health/live · /health/ready (= /health), 초안마다 JSON 로그 한 줄, Dockerfile
실행 (이 폴더 = 09-backend-integration/python/support-assistant 에서):
    conda activate ai-basic
    uvicorn app.main:app --port 8092
    → http://localhost:8092/docs (Swagger UI 가 기본으로 붙는다)
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.assistant.classify import repository as classification_repository
from app.assistant.mcp.tools import mcp_server
from app.assistant.router import router as assistant_router
from app.common.errors import register_exception_handlers
from app.dependencies import get_database, get_embedding_client, get_leak_markers, get_llm_client
from app.ops.metrics import SupportMetrics
from app.ops.router import router as ops_router
from app.order import repository as order_repository
from app.rag import repository as document_repository
from app.rag.router import router as document_router
from app.ticket import repository as ticket_repository
from app.ticket.router import router as ticket_router

# threadName 을 찍어서 "어느 스레드에서 돌았나" 를 본다 (def 핸들러 = 스레드 풀 = AnyIO worker thread)
# force=True (step09 에서 고침): 위 import 중 MCPServer(...) 생성자가 먼저 logging.basicConfig(format="%(message)s") 를 부른다
# (mcp SDK 의 configure_logging). basicConfig 는 루트에 핸들러가 이미 있으면 **아무것도 안 하므로** step05~08 의 앱 로그에는
# 시각·레벨이 없었다. force=True = 기존 루트 핸들러를 지우고 다시 설정. (Spring 이면 logback.xml 이 이기는 것과 같은 효과)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(threadName)s] %(name)s - %(message)s",
                    force=True)
# step08: ASSISTANT_LOG_LEVEL=DEBUG → LLM 에 보낸 프롬프트(가린 문의)를 로그로 확인. 운영에서는 INFO (문의 원문이 로그에 쌓이지 않게)
logging.getLogger("app.assistant").setLevel(os.getenv("ASSISTANT_LOG_LEVEL", "INFO").upper())


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 시작: 스키마·테이블 생성 + 샘플 문의 (Spring: ddl-auto=update + TicketDataInitializer)
    with get_database().connection() as conn:
        ticket_repository.init_schema(conn)          # step00 (기존 서비스)
        classification_repository.init_schema(conn) # step03 (옆 테이블)
        order_repository.init_schema(conn)          # step04 (기존 주문 시스템 흉내, 샘플 3건)
        document_repository.init_schema(conn)       # step06 (pgvector 확장 + 문서·조각 테이블. 샘플 문서는 안 넣는다)
    # step08: 내부 문서에만 있는 금액 (출력 가드레일 internal_leak). 샘플 문서로 기동 때 한 번 계산
    logging.getLogger(__name__).info("guardrail leak markers=%s", sorted(get_leak_markers()))
    # step05: MCP 세션 관리자 시작. 원래는 streamable_http_app() 이 만든 Starlette 앱의 lifespan 이 하는 일인데,
    # 우리는 그 앱의 **라우트만** 가져와 붙였으므로(아래) 여기서 직접 켠다. 안 켜면 /mcp 요청이 "Task group is not initialized" 로 실패
    async with mcp_server.session_manager.run():
        yield
    # 종료: LLM·임베딩 HTTP 클라이언트 연결 정리
    get_llm_client().close()
    get_embedding_client().close()


# step05: MCP Streamable HTTP 앱을 만든다 (Route("/mcp") 하나 + 세션 관리자).
# host 기본값 127.0.0.1 → DNS rebinding 방어가 켜진다 (Host 헤더가 localhost/127.0.0.1 일 때만 받음).
# 0.0.0.0 으로 열 때는 transport_security 로 허용 Host 를 직접 정해야 한다 (+ 인증).
_mcp_app = mcp_server.streamable_http_app(streamable_http_path="/mcp")


app = FastAPI(title="support-assistant (Python)", lifespan=lifespan)
# step09: 지표 묶음은 앱마다 하나 (전역 REGISTRY 를 쓰지 않는다 → 테스트는 app.state.metrics 를 새로 바꿔 끼운다)
app.state.metrics = SupportMetrics()
register_exception_handlers(app)
app.include_router(ops_router)         # step09: /metrics, /health, /health/live, /health/ready
app.include_router(ticket_router)      # step00: 기존 서비스
app.include_router(assistant_router)   # step01~: AI 기능 (옆에 붙임)
app.include_router(document_router)    # step06: 문서 등록 (RAG 의 "넣기"), step07: /documents/search
# step05: POST/GET/DELETE /mcp. app.mount("/mcp", ...) 가 아니라 라우트를 그대로 옮긴다:
#   mount 는 "/mcp/" 아래만 맞아서 "POST /mcp" 가 307 리다이렉트(→ /mcp/)가 된다 (실측).
#   Python MCP SDK 는 같은 출처의 307 은 따라가지만, 요청마다 한 번 더 왕복하고 리다이렉트를 안 따라가는 클라이언트는 실패한다.
app.router.routes.extend(_mcp_app.routes)
