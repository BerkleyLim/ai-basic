"""step01~04 (+07 검색 가짜): API 계층 (예외 → HTTP 상태, SSE 이벤트 모양). DB·LLM 대신 가짜를 Depends 로 끼운다
(Spring 의 @WebMvcTest + @MockBean 자리). TestClient 를 with 없이 쓰면 lifespan(DB 초기화)이 안 돈다.

실행: python -m pytest tests/test_assistant_api.py
"""
import json

from datetime import date, datetime

from fastapi.testclient import TestClient

from app.ai.errors import LlmUnavailableError
from app.ai.llm_client import FinishReason, LlmClient, LlmRequest, LlmResult
from app.assistant.service import AssistantService
from app.assistant.sse import sse_event
from app.common.errors import NotFoundError
from app.dependencies import get_assistant_service, get_ticket_service
from app.main import app
from app.order.models import OrderResponse, OrderStatus
from app.rag.retriever import Hit, SearchResult
from app.ticket.models import TicketResponse


class FakeTickets:
    def get(self, ticket_id: int) -> TicketResponse:
        if ticket_id != 1:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TicketResponse(id=1, customerName="김민수", title="환불 문의", content="못 받았어요",
                              status="OPEN", answer=None, createdAt=datetime(2026, 12, 1))


class FakeOrders:
    """step04: 기존 주문 시스템 자리 (조회만)"""
    def __init__(self):
        self.called_with: list[str] = []

    def find_by_customer(self, customer_name: str) -> list[OrderResponse]:
        self.called_with.append(customer_name)
        return [OrderResponse(orderId=1001, customerName=customer_name, item="무선 이어폰", quantity=1,
                              status=OrderStatus.DELAYED, orderedAt=date(2026, 11, 21), deliveredAt=None,
                              carrierNote="물류센터 출고 지연")]


FACT_1001 = "주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**"


class FakeLlm(LlmClient):
    def __init__(self, finish=FinishReason.STOP, error: Exception | None = None):
        self.finish, self.error = finish, error
        self.last: LlmRequest | None = None

    def generate(self, request: LlmRequest) -> LlmResult:
        self.last = request
        if self.error:
            raise self.error
        assert "<ticket>" in request.user_message     # 사용자 입력은 태그로 감싼다
        return LlmResult("안녕하세요,\n 고객님", self.finish, "fake", 3, 4)


class OneDocRetriever:
    """step07 검색 자리 (조각 하나를 늘 돌려준다). 검색 자체의 테스트는 test_rag_draft.py"""
    def hybrid_search(self, query: str, roles: list[str], k: int = 4) -> list[Hit]:
        return [Hit(1, 1, "환불 및 반품 규정", "1. 환불 신청 기간", "docs/refund_policy.md", "[환불 및 반품 규정 > 1. 환불 신청 기간]\n7일", 0.03)]

    def search(self, query: str, roles: list[str], k: int = 4) -> SearchResult:
        # step08: 고객용 검색은 search() (+ 벡터 유사도 최고값). 0.8 = 관련성 문턱(0.55) 통과
        return SearchResult(self.hybrid_search(query, roles, k), 0.8)


SOURCE = {"title": "환불 및 반품 규정", "section": "1. 환불 신청 기간", "sourceUri": "docs/refund_policy.md"}


def service(llm: LlmClient, tickets=None, orders=None) -> AssistantService:
    # 오늘 날짜 고정 (Spring: Clock.fixed). 날짜가 바뀌어도 테스트가 안 깨진다
    return AssistantService(tickets or FakeTickets(), orders or FakeOrders(), llm, OneDocRetriever(),
                            today=lambda: date(2026, 12, 3))


def api(llm: LlmClient) -> TestClient:
    app.dependency_overrides[get_assistant_service] = lambda: service(llm)
    app.dependency_overrides[get_ticket_service] = lambda: FakeTickets()
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_초안_200():
    r = api(FakeLlm()).post("/assistant/tickets/1/draft")
    assert r.status_code == 200
    assert r.json() == {"ticketId": 1, "draft": "안녕하세요,\n 고객님", "model": "fake", "inputTokens": 3, "outputTokens": 4,
                        "orderFacts": [FACT_1001],   # step04: "환불 문의" → 주문 관련 → 코드가 계산한 사실
                        "sources": [SOURCE],         # step07: 검색 결과 그대로 (백엔드가 붙임)
                        "searchQuery": "환불 문의 못 받았어요 배송 지연 출고 지연 취소",   # 문의 + DELAYED 힌트
                        "internalRefs": [],          # 헤더 없음 = agent
                        "needsReview": False, "violations": [], "piiMasked": [], "injectionSuspected": False}   # step08


def test_없는_문의_404_ProblemDetail():
    r = api(FakeLlm()).post("/assistant/tickets/999/draft")
    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["detail"] == "문의를 찾을 수 없습니다. id=999"


def test_잘리면_422_서버_다운은_503():
    assert api(FakeLlm(finish=FinishReason.LENGTH)).post("/assistant/tickets/1/draft").status_code == 422
    assert api(FakeLlm(error=LlmUnavailableError("down"))).post("/assistant/tickets/1/draft").status_code == 503


def test_검증_실패는_400_ProblemDetail_세_언어_같은_모양():
    """step10: FastAPI 기본 422 를 Node·Spring 과 같은 400 + errors[{field, message}] 로 (화면이 한 모양만 읽게)"""
    c = api(FakeLlm())
    r = c.post("/tickets", json={"customerName": " ", "title": "t", "content": "c"})
    assert r.status_code == 400
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["detail"] == "Invalid request content."
    assert r.json()["errors"] == [{"field": "customerName", "message": "공백일 수 없습니다"}]

    missing = c.post("/tickets", json={"title": "t", "content": "c"}).json()
    assert missing["errors"] == [{"field": "customerName", "message": "Field required"}]

    r = c.post("/tickets", content="{not json", headers={"Content-Type": "application/json"})
    assert (r.status_code, r.json()["detail"]) == (400, "요청 본문이 올바른 JSON 이 아닙니다.")

    r = c.get("/tickets/abc")
    assert (r.status_code, r.json()["detail"]) == (400, "ticket_id 는 양의 정수여야 합니다: abc")


def test_스트리밍_token_done_이벤트():
    r = api(FakeLlm()).post("/assistant/tickets/1/draft/stream")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    # 기본 stream() = 한 번에 생성 후 한 조각 (Spring default 메서드와 같다)
    assert r.text.startswith("event: token\ndata: 안녕하세요,\ndata:  고객님\n\n")
    # step07: done = DraftResponse 에서 ticketId·draft 를 뺀 것 (세 언어 같은 모양)
    done = json.loads(r.text.split("event: done\ndata: ", 1)[1].split("\n\n", 1)[0])
    assert list(done) == ["model", "inputTokens", "outputTokens", "orderFacts", "sources", "searchQuery", "internalRefs",
                          "needsReview", "violations", "piiMasked", "injectionSuspected"]   # step08: 가드레일 4개
    assert done["model"] == "fake" and done["inputTokens"] == 3 and done["outputTokens"] == 4
    assert done["sources"] == [{"title": "환불 및 반품 규정", "section": "1. 환불 신청 기간", "sourceUri": "docs/refund_policy.md"}]
    assert done["internalRefs"] == []


def test_스트리밍_없는_문의는_200_후_error_이벤트():
    r = api(FakeLlm()).post("/assistant/tickets/999/draft/stream")
    assert r.status_code == 200
    assert r.text == sse_event("error", {"message": "문의를 찾을 수 없습니다. id=999"})


def test_sse_줄바꿈과_앞_공백_보존():
    assert sse_event("token", " 김민수\n님") == "event: token\ndata:  김민수\ndata: 님\n\n"


# ---- step04: 주문 문의일 때만 주문 사실 (워크플로) ----

class LoginTickets(FakeTickets):
    def get(self, ticket_id: int) -> TicketResponse:
        return TicketResponse(id=2, customerName="이지은", title="로그인 오류", content="비밀번호를 바꾼 뒤 로그인이 안 됩니다",
                              status="OPEN", answer=None, createdAt=datetime(2026, 12, 1))


def test_주문_문의면_orders_태그로_사실을_넘긴다():
    llm, orders = FakeLlm(), FakeOrders()
    r = service(llm, orders=orders).draft(1)
    assert orders.called_with == ["김민수"]                         # 문의의 고객 이름으로 조회
    assert r.orderFacts == [FACT_1001]
    # step07: <documents> 뒤에 <orders> (step04 에서는 <orders> 로 시작했다)
    assert f"</documents>\n<orders>\n{FACT_1001}\n</orders>\n<ticket>\n" in llm.last.user_message
    assert "날짜를 다시 계산하지 말고" in llm.last.system


def test_주문과_무관한_문의는_주문을_조회하지_않는다():
    llm, orders = FakeLlm(), FakeOrders()
    r = service(llm, tickets=LoginTickets(), orders=orders).draft(2)
    assert orders.called_with == []                                # 08 통합: 로그인 문의에 배송 안내가 섞였던 문제
    assert r.orderFacts == []
    assert "<orders>" not in llm.last.user_message
