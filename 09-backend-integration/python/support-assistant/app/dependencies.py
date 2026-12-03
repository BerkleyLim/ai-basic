"""의존성 조립 (Spring 의 @Configuration + @Bean, 생성자 주입).

라우터는 `Depends(get_xxx)` 로 받기만 한다. lru_cache = 한 번만 만들어 공유 (싱글톤 Bean).
테스트에서는 `app.dependency_overrides[get_llm_client] = lambda: FakeLlm()` 처럼 바꿔 끼운다 (@MockBean 자리).

LLM 구현체 선택 = Spring 의 @ConditionalOnProperty(ai.provider). 지금은 자체 LLM 하나뿐이라 분기 없이 둔다.
"""

from functools import lru_cache

import psycopg
from fastapi import Depends, Request

from app.ai.embedding_client import EmbeddingClient
from app.ai.llm_client import LlmClient
from app.ai.openai_compatible import OpenAiCompatibleLlmClient
from app.ai.openai_compatible_embedding import OpenAiCompatibleEmbeddingClient
from app.assistant.classify.service import ClassificationService
from app.assistant.service import AssistantService
from app.common.config import get_settings
from app.common.db import Database
from app.order.service import OrderService
from app.rag.retriever import Retriever
from app.assistant.guardrails import internal_only_amounts
from app.rag.chunker import load_markdown
from app.rag.service import DOCS_DIR, DocumentService
from app.ticket.service import TicketService
from app.ops.health import COUNT_CHUNKS_SQL, HealthChecker
from app.ops.metrics import SupportMetrics


@lru_cache
def get_database() -> Database:
    return Database(get_settings().database_url)


@lru_cache
def get_llm_client() -> LlmClient:
    return OpenAiCompatibleLlmClient(get_settings())


@lru_cache
def get_ticket_service() -> TicketService:
    return TicketService(get_database())


@lru_cache
def get_order_service() -> OrderService:
    return OrderService(get_database())


def get_metrics(request: Request) -> SupportMetrics:
    """step09: 앱마다 하나인 지표 묶음 (main.py 의 app.state.metrics). 전역 REGISTRY 대신 → 테스트끼리 안 섞인다."""
    return request.app.state.metrics


def get_assistant_service(metrics: SupportMetrics = Depends(get_metrics)) -> AssistantService:
    # 오늘 날짜는 기본값 date.today (Spring 의 Clock.systemDefaultZone() Bean 자리)
    return AssistantService(get_ticket_service(), get_order_service(), get_llm_client(), get_retriever(),
                            leak_markers=get_leak_markers(), min_similarity=get_settings().min_similarity,
                            metrics=metrics)


def get_classification_service() -> ClassificationService:
    return ClassificationService(get_ticket_service(), get_llm_client(), get_database())


# ---- step06: 문서 등록 ----

@lru_cache
def get_embedding_client() -> EmbeddingClient:
    return OpenAiCompatibleEmbeddingClient(get_settings())


def get_document_service() -> DocumentService:
    return DocumentService(get_database(), get_embedding_client())


# ---- step07: 문서 검색 (하이브리드 + 권한 필터) ----

def get_retriever() -> Retriever:
    return Retriever(get_database(), get_embedding_client())


# ---- step08: 가드레일 ----

@lru_cache
def get_leak_markers() -> frozenset[str]:
    """내부(admin) 문서에만 있는 금액. 앱 안 샘플 문서(docs/*.md)로 계산 → {"5,000원", "10,000원"}.
    한계: POST /documents 로 새 내부 문서를 넣어도 여기는 안 바뀐다 (앱 재시작 + 파일 기준). 운영이면 DB 의 문서로 계산."""
    docs = [load_markdown(p) for p in sorted(DOCS_DIR.glob("*.md"))]
    return frozenset(internal_only_amounts([d.body for d in docs if d.access_role == "admin"],
                                           [d.body for d in docs if d.access_role != "admin"]))


# ---- step09: 운영 ----

def _count_chunks() -> int:
    # 헬스체크 전용: 연결 타임아웃 짧게 (요청용 5초보다). DB 가 죽었으면 3초 안에 down
    with psycopg.connect(get_settings().database_url, autocommit=True, connect_timeout=3) as conn:
        return conn.execute(COUNT_CHUNKS_SQL).fetchone()[0]


@lru_cache
def get_health_checker() -> HealthChecker:
    return HealthChecker(get_settings(), _count_chunks)
