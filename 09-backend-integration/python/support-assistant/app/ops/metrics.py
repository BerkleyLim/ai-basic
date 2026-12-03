"""지표 + 구조화 로그 (step09, Spring 의 Micrometer MeterRegistry + Actuator /actuator/prometheus 자리).

지표 이름·라벨·버킷은 08 support_service.py 와 **글자까지 같다** → 07 의 알림 규칙(alerts.yml)·대시보드를 그대로 쓴다.
    llm_requests_total{outcome}        ok | no_doc | needs_review | search_error | llm_error
    support_step_seconds{step}         order | search | llm
    llm_ttft_seconds, llm_request_seconds
    llm_tokens_total{kind}             input | output
    guardrail_violations_total{rule}   step08 의 6규칙
08 의 outcome mcp_error 는 뺐다 (이 앱은 문의·주문을 MCP 가 아니라 자기 DB 에서 바로 읽는다).

**레지스트리는 앱마다 하나** (`CollectorRegistry()`). prometheus_client 의 기본(전역) REGISTRY 를 쓰면
같은 이름을 두 번 등록할 때 에러가 나고, 테스트끼리 카운터가 섞인다 (Spring 으로 치면 static 싱글톤 vs Bean).

구조화 로그: 초안 요청마다 JSON 한 줄 (logger "app.ops.draft"). **문의 본문·초안 본문·개인정보는 넣지 않는다**
(번호·이름은 로그 수집기로 퍼지면 지우기 어렵다). 들어가는 것: 문의 번호, 결과, 모델, 토큰, 단계별 초, TTFT, 위반 rule 이름.
"""

import json
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

from app.ai.errors import LlmServerError, LlmUnavailableError
from app.assistant.guardrails import OUTPUT_RULES
from app.assistant.models import DraftResponse
from app.common.errors import AiResponseError, SearchUnavailableError

log = logging.getLogger("app.ops.draft")

BUCKETS = (0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300)   # 초. 7B 모델 초안은 수 초~수 분 (08 과 같다)
# 라벨 0 초기화 목록 (DESIGN 6: 07 카오스 훈련에서 첫 오류에 알림이 안 울렸던 사고 — 아래 SupportMetrics 참고)
ALL_OUTCOMES = ("ok", "no_doc", "needs_review", "search_error", "llm_error")
STEPS = ("order", "search", "llm")
TOKEN_KINDS = ("input", "output")


def outcome_of(x: DraftResponse | BaseException) -> str | None:
    """초안 결과 또는 예외 → llm_requests_total 의 outcome 라벨. None = **세지 않는다** (연습장 step09 와 같은 규칙).

    - 문의 없음(404)·잘못된 요청(400)·처음 보는 예외 → None. 사용자 오류는 서비스 장애가 아니다:
      LlmErrors 알림(`increase(...{outcome=~"llm_error|search_error"}) > 0`)이 오타 난 문의 번호로 울리면 안 된다.
    - LLM 을 안 불렀다(model "") → no_doc. 인젝션 의심으로 needsReview 여도 no_doc 이 먼저 (LLM 출력이 없으니)
    """
    if isinstance(x, SearchUnavailableError):
        return "search_error"
    if isinstance(x, (LlmUnavailableError, LlmServerError, AiResponseError)):
        return "llm_error"       # 다운·타임아웃(503), 서버 오류(502), 잘림·거절(422) — 셋 다 "LLM 단계에서 초안을 못 만듦"
    if isinstance(x, BaseException):
        return None
    if not x.model:
        return "no_doc"
    return "needs_review" if x.needsReview else "ok"


class SupportMetrics:
    """앱 하나의 지표 묶음. main.py 가 app.state.metrics 로 하나 만들고, 테스트는 매번 새로 만든다."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        r = self.registry
        self.step_seconds = Histogram("support_step_seconds", "단계별 시간", ["step"], buckets=BUCKETS, registry=r)
        self.ttft_seconds = Histogram("llm_ttft_seconds", "LLM 첫 토큰까지 시간", buckets=BUCKETS, registry=r)
        self.request_seconds = Histogram("llm_request_seconds", "초안 요청 전체 시간", buckets=BUCKETS, registry=r)
        self.requests = Counter("llm_requests_total", "초안 요청 결과", ["outcome"], registry=r)
        self.tokens = Counter("llm_tokens_total", "토큰 수", ["kind"], registry=r)
        self.violations = Counter("guardrail_violations_total", "출력 가드레일 위반", ["rule"], registry=r)
        # 라벨 값을 0 으로 **미리** 만든다. 안 만들면 첫 오류 때 시계열이 처음 생겨서(없음 → 1)
        # increase() 가 0 으로 계산되고 알림이 안 울린다 (07 카오스 훈련에서 실제로 겪음). 0 → 1 이어야 잡힌다
        for outcome in ALL_OUTCOMES:
            self.requests.labels(outcome)
        for step in STEPS:
            self.step_seconds.labels(step)
        for kind in TOKEN_KINDS:
            self.tokens.labels(kind)
        for rule in OUTPUT_RULES:
            self.violations.labels(rule)

    def render(self) -> tuple[bytes, str]:
        """GET /metrics 본문 (Prometheus 텍스트 형식) + Content-Type."""
        return generate_latest(self.registry), CONTENT_TYPE_LATEST

    def observe(self, ticket_id: int, stream: bool) -> "DraftObservation":
        return DraftObservation(self, ticket_id, stream)


class DraftObservation:
    """초안 요청 하나의 측정 (단계별 시간, TTFT) → 끝날 때 지표 + 로그 한 줄. 요청마다 새로 만든다 (스레드 공유 없음)."""

    def __init__(self, metrics: SupportMetrics, ticket_id: int, stream: bool):
        self._m = metrics
        self.ticket_id = ticket_id
        self.stream = stream
        self.started = time.perf_counter()
        self.steps: dict[str, float] = {}
        self.stage: str | None = None          # 지금(또는 마지막으로) 들어간 단계 → 실패하면 어디서 죽었나
        self.ttft: float | None = None
        self._llm_started: float | None = None

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """with obs.step("search"): ...  성공했을 때만 support_step_seconds 에 넣는다 (08 과 같다. 실패는 outcome 으로 센다)."""
        self.stage = name
        t0 = time.perf_counter()
        if name == "llm":
            self._llm_started = t0
        yield
        elapsed = time.perf_counter() - t0
        self.steps[name] = round(elapsed, 3)
        self._m.step_seconds.labels(name).observe(elapsed)

    def first_token(self) -> None:
        """LLM 이 첫 조각을 줬을 때 (TTFT = LLM 호출 시작 → 첫 조각). 두 번째부터는 무시."""
        if self.ttft is None and self._llm_started is not None:
            self.ttft = time.perf_counter() - self._llm_started
            self._m.ttft_seconds.observe(self.ttft)

    def finish(self, resp: DraftResponse) -> None:
        outcome = outcome_of(resp)
        self._m.requests.labels(outcome).inc()
        self._m.tokens.labels("input").inc(resp.inputTokens)
        self._m.tokens.labels("output").inc(resp.outputTokens)
        for v in resp.violations:
            self._m.violations.labels(v.rule).inc()
        total = self._total()
        self._m.request_seconds.observe(total)
        self._log(logging.INFO, outcome=outcome, model=resp.model, inputTokens=resp.inputTokens,
                  outputTokens=resp.outputTokens, needsReview=resp.needsReview,
                  violations=list(dict.fromkeys(v.rule for v in resp.violations)), total=total)

    def fail(self, e: BaseException) -> None:
        """예외로 끝남. 404·400 은 세지 않지만 로그는 남긴다 (요청마다 한 줄). 메시지는 안 남긴다 — 검색어(문의 본문)가 섞일 수 있다."""
        outcome = outcome_of(e)
        total = self._total()
        if outcome is not None:
            self._m.requests.labels(outcome).inc()
            self._m.request_seconds.observe(total)   # 404 처럼 바로 끝난 요청은 p95 를 낮춰 보이게 하므로 안 넣는다
        cause = e.__cause__
        self._log(logging.WARNING if outcome else logging.INFO, outcome=outcome, stage=self.stage,
                  error=type(e).__name__, cause=type(cause).__name__ if cause else None, total=total)

    def cancel(self) -> None:
        """스트림 중간에 클라이언트가 끊음 (화면 닫기). 서비스 장애가 아니라 세지 않는다."""
        self._log(logging.INFO, outcome=None, stage=self.stage, error="ClientDisconnected", total=self._total())

    def _total(self) -> float:
        return time.perf_counter() - self.started

    def _log(self, level: int, *, outcome: str | None, total: float, model: str | None = None,
             inputTokens: int = 0, outputTokens: int = 0, needsReview: bool = False,
             violations: list[str] | None = None, stage: str | None = None, error: str | None = None,
             cause: str | None = None) -> None:
        # 성공·실패 모두 같은 키 (로그 검색에서 필드가 있었다 없었다 하지 않게). 본문·검색어·개인정보 없음
        record = {
            "event": "draft", "ticket": self.ticket_id, "stream": self.stream, "outcome": outcome,
            "model": model, "inputTokens": inputTokens, "outputTokens": outputTokens,
            "steps": self.steps, "ttft": round(self.ttft, 3) if self.ttft is not None else None,
            "total": round(total, 3), "needsReview": needsReview, "violations": violations or [],
            "stage": stage, "error": error, "cause": cause,
        }
        log.log(level, json.dumps(record, ensure_ascii=False))
