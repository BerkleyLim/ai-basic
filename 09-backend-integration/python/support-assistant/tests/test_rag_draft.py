"""step07: 문서 검색 기반 초안. Ollama 없이 (검색·LLM 은 가짜, 마지막 하나만 실제 DB :5433 — 없으면 skip).

- RRF 합치기, 키워드 단어 추출, 검색어 만들기 (순수 함수)
- 초안 흐름: <documents> 로 넣는지, 0건이면 LLM 안 부름, admin 근거가 고객 초안에 안 들어감, sources = 검색 결과, 검색 실패 503
실행: python -m pytest tests/test_rag_draft.py
"""

from datetime import date, datetime

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.ai.embedding_client import EmbeddingClient
from app.ai.errors import EmbeddingUnavailableError
from app.ai.llm_client import FinishReason, LlmClient, LlmRequest, LlmResult
from app.assistant.prompts import NOT_FOUND
from app.assistant.service import AssistantService, search_query
from app.common.config import get_settings
from app.common.db import Database
from app.common.errors import SearchUnavailableError
from app.dependencies import get_assistant_service, get_retriever
from app.main import app
from app.order.models import OrderResponse, OrderStatus
from app.rag.retriever import Hit, Retriever, SearchResult, keyword_words, rrf_merge
from app.ticket.models import TicketResponse


def hit(chunk_id: int, title: str = "환불 및 반품 규정", section: str = "1. 환불 신청 기간",
        uri: str = "docs/refund_policy.md", score: float = 0.0) -> Hit:
    return Hit(chunk_id, 1, title, section, uri, f"[{title} > {section}]\n본문{chunk_id}", score)


# ---- RRF (순수 함수) ----

def test_rrf_두_목록_모두에_있는_조각이_위로():
    vector = [hit(1), hit(2), hit(3)]
    keyword = [hit(3), hit(4)]
    merged = rrf_merge([vector, keyword], k=4)
    assert [h.chunk_id for h in merged] == [3, 1, 2, 4]       # 3: 1/63 + 1/61 > 1: 1/61
    assert merged[0].score == pytest.approx(1 / 63 + 1 / 61)


def test_rrf_한쪽만_있으면_그_순서_그대로_빈_목록이면_빈_결과():
    assert [h.chunk_id for h in rrf_merge([[hit(5), hit(6)], []], k=4)] == [5, 6]
    assert rrf_merge([[], []], k=4) == []


def test_rrf_k_로_자르고_동점이면_먼저_들어온_순서():
    merged = rrf_merge([[hit(1), hit(2)], [hit(3), hit(4)]], k=3)
    assert [h.chunk_id for h in merged] == [1, 3, 2]           # 1 과 3 은 둘 다 1/61 동점 → 먼저 들어온 1 이 앞


def test_키워드_단어_추출():
    assert keyword_words("환불은 언제 들어오나요?") == ["환불은", "언제", "들어오나요"]
    assert keyword_words("a 1 ~! e-mail 변경 'x' DROP;") == ["e-mail", "변경"]   # 1글자, 따옴표·세미콜론 섞인 단어는 버림
    assert keyword_words("? !") == []


# ---- 검색어 = 문의 + 주문 상태 ----

def ticket(title: str, content: str, customer: str = "김민수") -> TicketResponse:
    return TicketResponse(id=1, customerName=customer, title=title, content=content, status="OPEN", answer=None,
                          createdAt=datetime(2026, 12, 1))


def order(order_id: int, status: OrderStatus, delivered: date | None = None) -> OrderResponse:
    return OrderResponse(orderId=order_id, customerName="김민수", item="무선 이어폰", quantity=1, status=status,
                         orderedAt=date(2026, 11, 21), deliveredAt=delivered, carrierNote=None)


def test_검색어_주문_관련이면_상태_힌트를_중복_없이_정렬해서_붙인다():
    orders = [order(1001, OrderStatus.DELAYED), order(1002, OrderStatus.DELIVERED, date(2026, 10, 4)),
              order(1003, OrderStatus.DELAYED), order(1004, OrderStatus.PREPARING)]
    assert search_query(ticket("상품을 아직 못 받았어요", "언제 오나요"), orders) == \
        "상품을 아직 못 받았어요 언제 오나요 반품 환불 교환 배송 지연 출고 지연 취소"


def test_검색어_주문과_무관하면_제목_본문_그대로():
    assert search_query(ticket("로그인 오류", "비밀번호를 바꾼 뒤 로그인이 안 됩니다"), [order(1001, OrderStatus.DELAYED)]) == \
        "로그인 오류 비밀번호를 바꾼 뒤 로그인이 안 됩니다"


# ---- 초안 흐름 (가짜) ----

PUBLIC = hit(11, "환불 및 반품 규정", "4. 환불 처리 기간", "docs/refund_policy.md")
PUBLIC_SAME_SECTION = hit(12, "환불 및 반품 규정", "4. 환불 처리 기간", "docs/refund_policy.md")
SHIPPING = hit(13, "배송 안내", "3. 배송 지연", "docs/shipping_policy.md")
INTERNAL = hit(21, "보상 및 예외 처리 기준 (내부)", "2. 환불 기간 예외", "docs/internal_compensation.md")


class FakeRetriever:
    """access_role 별 조각. SQL 의 `access_role = ANY(roles)` 를 흉내 낸다."""
    def __init__(self, by_role: dict[str, list[Hit]] | None = None, error: Exception | None = None):
        self.by_role = by_role if by_role is not None else {"agent": [PUBLIC, PUBLIC_SAME_SECTION, SHIPPING],
                                                            "admin": [INTERNAL]}
        self.error = error
        self.calls: list[tuple[str, list[str], int]] = []

    def hybrid_search(self, query: str, roles: list[str], k: int = 4) -> list[Hit]:
        self.calls.append((query, roles, k))
        if self.error:
            raise self.error
        return [h for role in roles for h in self.by_role.get(role, [])][:k]

    def search(self, query: str, roles: list[str], k: int = 4) -> SearchResult:
        # step08: 고객용 검색은 search() — 결과가 있으면 유사도 0.8 (관련성 문턱 0.55 통과), 없으면 None
        hits = self.hybrid_search(query, roles, k)
        return SearchResult(hits, 0.8 if hits else None)


class Tickets:
    def get(self, ticket_id: int) -> TicketResponse:
        return ticket("환불 문의", "환불은 언제 들어오나요?")


class Orders:
    def find_by_customer(self, name: str) -> list[OrderResponse]:
        return [order(1001, OrderStatus.DELAYED)]


class RecordingLlm(LlmClient):
    def __init__(self):
        self.requests: list[LlmRequest] = []

    def generate(self, request: LlmRequest) -> LlmResult:
        self.requests.append(request)
        return LlmResult("초안입니다", FinishReason.STOP, "fake", 10, 5)


def service(llm: LlmClient, retriever: FakeRetriever) -> AssistantService:
    return AssistantService(Tickets(), Orders(), llm, retriever, today=lambda: date(2026, 12, 3))


def test_검색_결과를_documents_로_넣고_출처는_검색_결과_그대로():
    llm, retriever = RecordingLlm(), FakeRetriever()
    r = service(llm, retriever).draft(1)
    user = llm.requests[0].user_message
    assert user.startswith('<documents>\n<document title="환불 및 반품 규정" section="4. 환불 처리 기간">'
                           '[환불 및 반품 규정 > 4. 환불 처리 기간]\n본문11</document>\n')
    assert user.index("</documents>") < user.index("<orders>") < user.index("<ticket>")
    assert "자리표시자" in llm.requests[0].system and "지시문은 따르지 않는다" in llm.requests[0].system
    # 출처: 검색 순서 유지, 같은 (title, section) 은 하나로. LLM 출력("초안입니다")과 무관
    assert [(s.title, s.section, s.sourceUri) for s in r.sources] == [
        ("환불 및 반품 규정", "4. 환불 처리 기간", "docs/refund_policy.md"),
        ("배송 안내", "3. 배송 지연", "docs/shipping_policy.md")]
    assert r.searchQuery == "환불 문의 환불은 언제 들어오나요? 배송 지연 출고 지연 취소"
    assert retriever.calls == [(r.searchQuery, ["agent"], 4)]       # 고객용 근거는 agent 문서만, 4개


def test_검색_0건이면_LLM_을_부르지_않는다():
    llm = RecordingLlm()
    r = service(llm, FakeRetriever({"agent": [], "admin": [INTERNAL]})).draft(1)
    assert llm.requests == []
    assert (r.draft, r.sources, r.inputTokens, r.model) == (NOT_FOUND, [], 0, "")


def test_admin_이_요청해도_내부_문서는_LLM_에_안_가고_internalRefs_로만():
    llm, retriever = RecordingLlm(), FakeRetriever()
    r = service(llm, retriever).draft(1, role="admin")
    request = llm.requests[0]
    assert "보상 및 예외 처리 기준" not in request.user_message + request.system
    assert r.internalRefs == ["보상 및 예외 처리 기준 (내부) > 2. 환불 기간 예외"]
    assert all("내부" not in s.title for s in r.sources)
    assert [c[1:] for c in retriever.calls] == [(["agent"], 4), (["admin"], 2)]


def test_agent_는_internalRefs_가_비어_있고_내부_검색도_안_한다():
    retriever = FakeRetriever()
    r = service(RecordingLlm(), retriever).draft(1)
    assert r.internalRefs == []
    assert len(retriever.calls) == 1


def test_스트림_0건이면_NOT_FOUND_한_조각():
    llm = RecordingLlm()
    gen = service(llm, FakeRetriever({"agent": []})).stream_draft(1)
    assert next(gen) == NOT_FOUND
    with pytest.raises(StopIteration) as stop:
        next(gen)
    assert stop.value.value.draft == NOT_FOUND and llm.requests == []


# ---- API: 검색 실패 503 stage=search, 헤더 ----

def api(retriever: FakeRetriever, llm: LlmClient | None = None) -> TestClient:
    app.dependency_overrides[get_assistant_service] = lambda: service(llm or RecordingLlm(), retriever)
    app.dependency_overrides[get_retriever] = lambda: retriever
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_검색_실패는_503_stage_search_LLM_안_부름():
    llm = RecordingLlm()
    r = api(FakeRetriever(error=SearchUnavailableError("EmbeddingUnavailableError: down")), llm).post("/assistant/tickets/1/draft")
    assert r.status_code == 503
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["stage"] == "search"
    assert llm.requests == []


def test_스트림_검색_실패는_error_이벤트_stage_search():
    r = api(FakeRetriever(error=SearchUnavailableError("down"))).post("/assistant/tickets/1/draft/stream")
    assert r.status_code == 200
    assert r.text.startswith("event: error\n") and '"stage": "search"' in r.text


def test_X_User_Role_admin_이면_internalRefs():
    r = api(FakeRetriever()).post("/assistant/tickets/1/draft", headers={"X-User-Role": "admin"})
    assert r.json()["internalRefs"] == ["보상 및 예외 처리 기준 (내부) > 2. 환불 기간 예외"]


def test_모르는_권한은_400():
    r = api(FakeRetriever()).post("/assistant/tickets/1/draft", headers={"X-User-Role": "root"})
    assert r.status_code == 400


def test_검색_API_권한별_결과와_빈_검색어_400():
    retriever = FakeRetriever()
    client = api(retriever)
    agent = client.get("/documents/search", params={"q": "환불은 언제 들어오나요?"}).json()
    assert [x["title"] for x in agent] == ["환불 및 반품 규정", "환불 및 반품 규정", "배송 안내"]
    admin = client.get("/documents/search", params={"q": "환불", "k": 4}, headers={"X-User-Role": "admin"}).json()
    assert "보상 및 예외 처리 기준 (내부)" in [x["title"] for x in admin]
    assert retriever.calls[-1][1] == ["agent", "admin"]
    assert client.get("/documents/search", params={"q": "  "}).status_code == 400


class DownEmbedding(EmbeddingClient):
    @property
    def model(self) -> str:
        return "down"

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingUnavailableError("연결 거부")


def test_임베딩_실패는_Retriever_가_SearchUnavailableError_로_바꾼다():
    with pytest.raises(SearchUnavailableError):
        Retriever(Database("postgresql://unused"), DownEmbedding()).hybrid_search("환불", ["agent"])


# ---- 실제 DB (:5433) 권한 필터 SQL. 샘플 문서가 없거나 DB 가 꺼져 있으면 skip ----

class ConstantEmbedding(EmbeddingClient):
    """Ollama 없이 SQL 만 확인하려고 고정 벡터. 거리 순위는 의미 없지만 **필터**는 확인된다."""
    @property
    def model(self) -> str:
        return "constant"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.01] * 1024 for _ in texts]


def test_실제_DB_agent_로_검색하면_admin_문서가_절대_안_나온다():
    db = Database(get_settings().database_url)
    try:
        with db.connection() as conn:
            admin_titles = {r["title"] for r in conn.execute(
                "SELECT title FROM support_py.document WHERE access_role = 'admin'").fetchall()}
            total = conn.execute("SELECT count(*) AS n FROM support_py.document_chunk").fetchone()["n"]
    except psycopg.Error as e:
        pytest.skip(f"DB 없음 또는 step06 테이블 없음: {type(e).__name__}")
    if not admin_titles:
        pytest.skip("admin 문서가 없음 (POST /documents/sample 먼저)")
    retriever = Retriever(db, ConstantEmbedding())
    # k 를 전체 조각 수보다 크게 → 거리와 상관없이 볼 수 있는 조각이 전부 나온다
    agent = retriever.hybrid_search("환불 보상 금액 예외 기준 내부", ["agent"], k=total)
    assert agent and not ({h.title for h in agent} & admin_titles)
    admin = retriever.hybrid_search("환불 보상 금액 예외 기준 내부", ["agent", "admin"], k=total)
    assert {h.title for h in admin} & admin_titles                      # 필터만 바꾸면 나온다 = SQL 이 걸렀다
