"""step09: 운영 — 지표·헬스체크·구조화 로그. LLM·DB 없이 (헬스체크의 LLM 서버는 이 테스트가 띄우는 가짜 HTTP 서버).

- /metrics: 기동 직후 라벨 0 (outcome="search_error"} 0), 버킷 08 과 같음
- outcome: 성공·검색 실패·LLM 실패·no_doc·needs_review 각각 +1, 404 는 안 셈, 스트림도 같게
- 위반 rule 카운터, 토큰, TTFT
- 헬스체크: 모델 있음 UP 200 / 모델 없음·연결 거부 DOWN 503, chunks=0 은 UP, liveness 는 항상 200
- 구조화 로그: JSON 한 줄, 문의 본문·초안 본문·개인정보 없음
실행: python -m pytest tests/test_ops.py
"""

import asyncio
import json
import logging
import socket
import threading
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.ai.errors import LlmServerError, LlmUnavailableError
from app.ai.llm_client import FinishReason, LlmClient, LlmRequest, LlmResult
from app.assistant.guardrails import OUTPUT_RULES
from app.assistant.models import DraftResponse
from app.assistant.service import AssistantService
from app.common.config import Settings
from app.common.errors import AiResponseError, BadRequestError, NotFoundError, SearchUnavailableError
from app.dependencies import get_assistant_service, get_health_checker
from app.main import app
from app.ops.health import HealthChecker, judge, model_listed
from app.ops.metrics import ALL_OUTCOMES, BUCKETS, SupportMetrics, outcome_of
from app.rag.retriever import Hit, SearchResult
from app.ticket.models import TicketResponse

PHONE = "010-1234-5678"
CONTENT = f"제 번호 {PHONE} 로 연락 주세요. 출고 전인데 받는 주소를 바꾸고 싶어요."
DRAFT_TEXT = "출고 전이면 마이페이지에서 배송지를 바꾸실 수 있습니다."
DOC = Hit(1, 1, "배송 안내", "4. 배송지 변경", "docs/shipping_policy.md",
          "[배송 안내 > 4. 배송지 변경]\n출고 전이면 마이페이지에서 배송지를 바꿀 수 있습니다.", 0.03)


class Tickets:
    def get(self, ticket_id: int) -> TicketResponse:
        if ticket_id != 7:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TicketResponse(id=7, customerName="김민수", title="배송지 변경", content=CONTENT, status="OPEN",
                              answer=None, createdAt=datetime(2026, 12, 3))


class NoOrders:
    def find_by_customer(self, name: str) -> list:
        return []


class Retriever:
    def __init__(self, similarity: float | None = 0.8, error: Exception | None = None):
        self.similarity, self.error = similarity, error

    def search(self, query: str, roles: list[str], k: int = 4) -> SearchResult:
        if self.error:
            raise self.error
        return SearchResult([DOC], self.similarity)

    def hybrid_search(self, query: str, roles: list[str], k: int = 4) -> list[Hit]:
        return [DOC]


class Llm(LlmClient):
    def __init__(self, text: str = DRAFT_TEXT, finish: FinishReason = FinishReason.STOP, error: Exception | None = None):
        self.text, self.finish, self.error = text, finish, error
        self.calls = 0

    def generate(self, request: LlmRequest) -> LlmResult:
        self.calls += 1
        if self.error:
            raise self.error
        return LlmResult(self.text, self.finish, "qwen2.5:7b", 900, 120)


@pytest.fixture
def metrics():
    # 테스트마다 새 레지스트리 (앱 전역 카운터와 안 섞인다)
    m = SupportMetrics()
    app.state.metrics = m
    yield m
    app.dependency_overrides.clear()
    app.state.metrics = SupportMetrics()


def client(metrics: SupportMetrics, llm: Llm | None = None, retriever: Retriever | None = None) -> TestClient:
    app.dependency_overrides[get_assistant_service] = lambda: AssistantService(
        Tickets(), NoOrders(), llm or Llm(), retriever or Retriever(), today=lambda: date(2026, 12, 3),
        leak_markers=frozenset({"5,000원"}), metrics=metrics)
    return TestClient(app)


def count(m: SupportMetrics, outcome: str) -> float:
    return m.registry.get_sample_value("llm_requests_total", {"outcome": outcome})


def counts(m: SupportMetrics) -> dict[str, float]:
    return {o: count(m, o) for o in ALL_OUTCOMES}


# ---- /metrics: 라벨 0 초기화, 이름·버킷 ----

def test_기동_직후_metrics_에_모든_라벨이_0으로_있다(metrics):
    r = TestClient(app).get("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    text = r.text
    for outcome in ALL_OUTCOMES:
        assert f'llm_requests_total{{outcome="{outcome}"}} 0.0' in text
    assert 'outcome="mcp_error"' not in text                       # 이 앱엔 MCP 호출이 없다
    for rule in OUTPUT_RULES:
        assert f'guardrail_violations_total{{rule="{rule}"}} 0.0' in text
    assert 'llm_tokens_total{kind="input"} 0.0' in text and 'llm_tokens_total{kind="output"} 0.0' in text
    assert 'support_step_seconds_count{step="search"} 0.0' in text
    assert "llm_ttft_seconds_count 0.0" in text and "llm_request_seconds_count 0.0" in text


def test_버킷은_08_과_같다(metrics):
    text = TestClient(app).get("/metrics").text
    les = [line.split('le="')[1].split('"')[0] for line in text.splitlines() if line.startswith("llm_request_seconds_bucket")]
    assert les == ["0.5", "1.0", "2.0", "5.0", "10.0", "20.0", "30.0", "60.0", "120.0", "300.0", "+Inf"]
    assert BUCKETS == (0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300)


# ---- outcome 별 +1 ----

def test_성공은_ok_토큰_TTFT_단계별_시간(metrics):
    r = client(metrics).post("/assistant/tickets/7/draft")
    assert r.status_code == 200 and r.json()["needsReview"] is False
    assert counts(metrics) == {"ok": 1, "no_doc": 0, "needs_review": 0, "search_error": 0, "llm_error": 0}
    g = metrics.registry.get_sample_value
    assert g("llm_tokens_total", {"kind": "input"}) == 900 and g("llm_tokens_total", {"kind": "output"}) == 120
    assert g("llm_ttft_seconds_count") == 1 and g("llm_request_seconds_count") == 1
    for step in ("order", "search", "llm"):
        assert g("support_step_seconds_count", {"step": step}) == 1


def test_검색_실패는_search_error_503(metrics):
    r = client(metrics, retriever=Retriever(error=SearchUnavailableError("EmbeddingUnavailableError: down"))) \
        .post("/assistant/tickets/7/draft")
    assert r.status_code == 503 and r.json()["stage"] == "search"
    assert count(metrics, "search_error") == 1 and count(metrics, "ok") == 0
    g = metrics.registry.get_sample_value
    assert g("support_step_seconds_count", {"step": "search"}) == 0   # 실패한 단계는 시간 히스토그램에 안 넣는다
    assert g("llm_request_seconds_count") == 1


@pytest.mark.parametrize("llm, status", [
    (Llm(error=LlmUnavailableError("down")), 503),
    (Llm(error=LlmServerError(404, "model not found")), 502),
    (Llm(finish=FinishReason.LENGTH), 422),
])
def test_LLM_실패는_llm_error(metrics, llm, status):
    assert client(metrics, llm=llm).post("/assistant/tickets/7/draft").status_code == status
    assert count(metrics, "llm_error") == 1 and count(metrics, "ok") == 0
    assert metrics.registry.get_sample_value("llm_ttft_seconds_count") == (1 if status == 422 else 0)


def test_관련성_문턱_미만은_no_doc_LLM_안_부름(metrics):
    llm = Llm()
    r = client(metrics, llm=llm, retriever=Retriever(similarity=0.3)).post("/assistant/tickets/7/draft")
    assert r.status_code == 200 and r.json()["model"] == ""
    assert count(metrics, "no_doc") == 1 and llm.calls == 0
    assert metrics.registry.get_sample_value("llm_ttft_seconds_count") == 0


def test_위반이면_needs_review_와_rule_카운터(metrics):
    llm = Llm(text="[회사명] 입니다. 7일 이상이면 5,000원 보상, [주문 링크] 참고")
    r = client(metrics, llm=llm).post("/assistant/tickets/7/draft")
    assert r.json()["needsReview"] is True
    assert count(metrics, "needs_review") == 1 and count(metrics, "ok") == 0
    v = {rule: metrics.registry.get_sample_value("guardrail_violations_total", {"rule": rule}) for rule in OUTPUT_RULES}
    assert v == {"password_request": 0, "claimed_action": 0, "foreign_script": 0, "internal_leak": 1,
                 "invented_contact": 0, "placeholder": 2,                 # 위반 한 건마다 +1
                 "prompt_leak": 0, "not_found_mixed": 0}                  # step10 후속 규칙도 0 으로 미리 보인다


def test_없는_문의_404_와_잘못된_권한_400_은_세지_않는다(metrics):
    c = client(metrics)
    assert c.post("/assistant/tickets/999/draft").status_code == 404
    assert c.post("/assistant/tickets/7/draft", headers={"X-User-Role": "root"}).status_code == 400
    assert sum(counts(metrics).values()) == 0
    assert metrics.registry.get_sample_value("llm_request_seconds_count") == 0


def test_스트림도_같은_지표(metrics):
    c = client(metrics)
    r = c.post("/assistant/tickets/7/draft/stream")
    assert r.status_code == 200 and "event: done" in r.text
    bad = client(metrics, retriever=Retriever(error=SearchUnavailableError("down"))).post("/assistant/tickets/7/draft/stream")
    assert '"stage": "search"' in bad.text                       # 200 + error 이벤트여도 지표는 search_error
    assert counts(metrics) == {"ok": 1, "no_doc": 0, "needs_review": 0, "search_error": 1, "llm_error": 0}
    assert metrics.registry.get_sample_value("llm_ttft_seconds_count") == 1


def test_metrics_실제_출력에서_0에서_1로(metrics):
    c = client(metrics, retriever=Retriever(error=SearchUnavailableError("down")))
    assert 'llm_requests_total{outcome="search_error"} 0.0' in c.get("/metrics").text
    c.post("/assistant/tickets/7/draft")
    assert 'llm_requests_total{outcome="search_error"} 1.0' in c.get("/metrics").text


def test_outcome_of_규칙():
    resp = DraftResponse(ticketId=1, draft="x", model="m", inputTokens=1, outputTokens=1)
    assert outcome_of(resp) == "ok"
    assert outcome_of(resp.model_copy(update={"needsReview": True})) == "needs_review"
    # LLM 을 안 불렀으면 인젝션 의심(needsReview)이어도 no_doc
    assert outcome_of(resp.model_copy(update={"model": "", "needsReview": True})) == "no_doc"
    assert outcome_of(SearchUnavailableError("x")) == "search_error"
    assert outcome_of(AiResponseError("잘림")) == "llm_error"
    assert outcome_of(NotFoundError("x")) is None and outcome_of(BadRequestError("x")) is None
    assert outcome_of(RuntimeError("처음 보는 예외")) is None


# ---- 구조화 로그 ----

def test_구조화_로그는_JSON_한_줄_본문과_개인정보_없음(metrics, caplog):
    caplog.set_level(logging.INFO, logger="app.ops.draft")
    client(metrics, llm=Llm(text=DRAFT_TEXT + " [회사명]")).post("/assistant/tickets/7/draft")
    client(metrics, retriever=Retriever(error=SearchUnavailableError("EmbeddingUnavailableError: 질문=" + CONTENT))) \
        .post("/assistant/tickets/7/draft")
    lines = [r.getMessage() for r in caplog.records if r.name == "app.ops.draft"]
    assert len(lines) == 2
    ok, failed = (json.loads(line) for line in lines)
    assert ok["outcome"] == "needs_review" and ok["ticket"] == 7 and ok["model"] == "qwen2.5:7b"
    assert (ok["inputTokens"], ok["outputTokens"], ok["violations"]) == (900, 120, ["placeholder"])
    assert set(ok["steps"]) == {"order", "search", "llm"} and ok["ttft"] is not None and ok["needsReview"] is True
    assert (failed["outcome"], failed["stage"], failed["error"]) == ("search_error", "search", "SearchUnavailableError")
    assert set(ok) == set(failed)                                   # 성공·실패 같은 키
    joined = "\n".join(lines)
    for secret in (PHONE, "[전화번호]", "연락 주세요", "마이페이지", "배송지 변경"):   # 본문·초안·제목·가린 글 모두 없음
        assert secret not in joined


def test_앱_로그_형식에_시각과_레벨이_있다():
    # mcp SDK 가 먼저 basicConfig(format="%(message)s") 를 불러도 main.py 의 force=True 가 이긴다
    fmt = logging.getLogger().handlers[0].formatter._fmt
    assert "%(asctime)s" in fmt and "%(levelname)s" in fmt


# ---- 헬스체크 (가짜 LLM 서버) ----

class FakeModels(BaseHTTPRequestHandler):
    models: list[str] = []

    def do_GET(self):  # noqa: N802
        body = json.dumps({"object": "list", "data": [{"id": m} for m in self.models]}).encode()
        self.send_response(200 if self.path == "/v1/models" else 404)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_server():
    servers = []

    def start(models: list[str]) -> str:
        handler = type("Handler", (FakeModels,), {"models": models})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}/v1"
    yield start
    for s in servers:
        s.shutdown()
        s.server_close()


def closed_port() -> str:
    # 빈 포트를 하나 받아서 바로 닫는다 → 연결 거부 (포트 1 같은 특수 포트는 쓰지 않는다)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return f"http://127.0.0.1:{port}/v1"


def checker(llm_url: str, embedding_url: str, chunks=lambda: 17) -> HealthChecker:
    settings = Settings(database_url="postgresql://unused", llm_base_url=llm_url, llm_api_key="", llm_model="qwen2.5:7b",
                        llm_max_tokens=10, llm_timeout=1, embedding_base_url=embedding_url, embedding_model="bge-m3")
    return HealthChecker(settings, chunks, timeout=2)


def test_헬스_모델이_있으면_UP_200(fake_server):
    url = fake_server(["bge-m3:latest", "qwen2.5:7b"])               # Ollama 는 bge-m3 → bge-m3:latest
    app.dependency_overrides[get_health_checker] = lambda: checker(url, url)
    try:
        c = TestClient(app)
        for path in ("/health/ready", "/health"):
            r = c.get(path)
            assert r.status_code == 200
            assert r.json() == {"status": "UP", "checks": {"db": "ok (chunks=17)", "llm": "ok (qwen2.5:7b)",
                                                           "embedding": "ok (bge-m3)"}, "degraded": []}
    finally:
        app.dependency_overrides.clear()


def test_헬스_임베딩_모델_없음_연결_거부는_200_degraded_liveness_도_200(fake_server):
    # step10: llm·embedding down 은 트래픽을 빼지 않는다 (UP + degraded). 503 은 db 만
    url = fake_server(["qwen2.5:7b"])                                 # 임베딩 모델을 안 받은 서버
    app.dependency_overrides[get_health_checker] = lambda: checker(url, url)
    try:
        c = TestClient(app)
        r = c.get("/health/ready")
        assert r.status_code == 200 and r.json()["status"] == "UP" and r.json()["degraded"] == ["embedding"]
        assert r.json()["checks"]["embedding"] == "down: model not loaded (bge-m3)"
        assert r.json()["checks"]["llm"] == "ok (qwen2.5:7b)"
        app.dependency_overrides[get_health_checker] = lambda: checker(url, closed_port())
        r = c.get("/health/ready")
        assert r.status_code == 200 and r.json()["checks"]["embedding"] == "down: ConnectError"
        assert c.get("/health/live").status_code == 200                # 의존성이 죽어도 liveness 는 살아 있다
        assert c.get("/health/live").json() == {"status": "UP"}
    finally:
        app.dependency_overrides.clear()


def test_헬스_DB_청크_0은_UP_경고_DB_예외는_DOWN(fake_server):
    url = fake_server(["qwen2.5:7b", "bge-m3"])
    up, body = asyncio.run(checker(url, url, chunks=lambda: 0).readiness())
    assert up and body["checks"]["db"].startswith("ok (chunks=0")

    def db_down() -> int:
        raise ConnectionRefusedError("5433")
    up, body = asyncio.run(checker(url, url, chunks=db_down).readiness())
    assert not up and body["checks"]["db"] == "down: ConnectionRefusedError"
    assert body["status"] == "DOWN" and body["degraded"] == []


def test_헬스_판정_db_만_DOWN_을_만든다():
    assert judge({"db": "ok (chunks=1)", "llm": "down: ReadTimeout", "embedding": "down: ConnectError"}) == (
        True, {"status": "UP", "checks": {"db": "ok (chunks=1)", "llm": "down: ReadTimeout",
                                          "embedding": "down: ConnectError"}, "degraded": ["llm", "embedding"]})
    assert judge({"db": "down: OperationalError", "llm": "ok (m)"})[0] is False
    assert judge({"llm": "ok (m)"})[0] is False      # db 결과가 없으면 not ready


def test_모델_이름_latest_처리():
    assert model_listed("bge-m3", ["bge-m3:latest"]) and model_listed("qwen2.5:7b", ["qwen2.5:7b"])
    assert not model_listed("qwen2.5:7b", ["qwen2.5:14b"])
