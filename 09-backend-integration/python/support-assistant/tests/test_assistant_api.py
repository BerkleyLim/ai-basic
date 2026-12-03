"""step01~03: API 계층 (예외 → HTTP 상태, SSE 이벤트 모양). DB·LLM 대신 가짜를 Depends 로 끼운다
(Spring 의 @WebMvcTest + @MockBean 자리). TestClient 를 with 없이 쓰면 lifespan(DB 초기화)이 안 돈다.

실행: python -m pytest tests/test_assistant_api.py
"""

from datetime import datetime

from fastapi.testclient import TestClient

from app.ai.errors import LlmUnavailableError
from app.ai.llm_client import FinishReason, LlmClient, LlmRequest, LlmResult
from app.assistant.service import AssistantService
from app.assistant.sse import sse_event
from app.common.errors import NotFoundError
from app.dependencies import get_assistant_service, get_ticket_service
from app.main import app
from app.ticket.models import TicketResponse


class FakeTickets:
    def get(self, ticket_id: int) -> TicketResponse:
        if ticket_id != 1:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TicketResponse(id=1, customerName="김민수", title="환불 문의", content="못 받았어요",
                              status="OPEN", answer=None, createdAt=datetime(2026, 12, 1))


class FakeLlm(LlmClient):
    def __init__(self, finish=FinishReason.STOP, error: Exception | None = None):
        self.finish, self.error = finish, error

    def generate(self, request: LlmRequest) -> LlmResult:
        if self.error:
            raise self.error
        assert "<ticket>" in request.user_message     # 사용자 입력은 태그로 감싼다
        return LlmResult("안녕하세요,\n 고객님", self.finish, "fake", 3, 4)


def api(llm: LlmClient) -> TestClient:
    app.dependency_overrides[get_assistant_service] = lambda: AssistantService(FakeTickets(), llm)
    app.dependency_overrides[get_ticket_service] = lambda: FakeTickets()
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_초안_200():
    r = api(FakeLlm()).post("/assistant/tickets/1/draft")
    assert r.status_code == 200
    assert r.json() == {"ticketId": 1, "draft": "안녕하세요,\n 고객님", "model": "fake", "inputTokens": 3, "outputTokens": 4}


def test_없는_문의_404_ProblemDetail():
    r = api(FakeLlm()).post("/assistant/tickets/999/draft")
    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["detail"] == "문의를 찾을 수 없습니다. id=999"


def test_잘리면_422_서버_다운은_503():
    assert api(FakeLlm(finish=FinishReason.LENGTH)).post("/assistant/tickets/1/draft").status_code == 422
    assert api(FakeLlm(error=LlmUnavailableError("down"))).post("/assistant/tickets/1/draft").status_code == 503


def test_검증_실패는_FastAPI_기본_422():
    r = api(FakeLlm()).post("/tickets", json={"customerName": " ", "title": "t", "content": "c"})
    assert r.status_code == 422     # Spring @Valid 는 400


def test_스트리밍_token_done_이벤트():
    r = api(FakeLlm()).post("/assistant/tickets/1/draft/stream")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    # 기본 stream() = 한 번에 생성 후 한 조각 (Spring default 메서드와 같다)
    assert r.text.startswith("event: token\ndata: 안녕하세요,\ndata:  고객님\n\n")
    assert 'event: done\ndata: {"model": "fake", "inputTokens": 3, "outputTokens": 4}' in r.text


def test_스트리밍_없는_문의는_200_후_error_이벤트():
    r = api(FakeLlm()).post("/assistant/tickets/999/draft/stream")
    assert r.status_code == 200
    assert r.text == sse_event("error", {"message": "문의를 찾을 수 없습니다. id=999"})


def test_sse_줄바꿈과_앞_공백_보존():
    assert sse_event("token", " 김민수\n님") == "event: token\ndata:  김민수\ndata: 님\n\n"
