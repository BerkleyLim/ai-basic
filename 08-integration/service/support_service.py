"""SupportAssistantService — 01~07 을 한 요청 안에서 합친 답변 초안 서비스 (노트의 결론 그대로)

한 요청에서 일어나는 일 (순서는 **코드가** 정한다 = 워크플로. 05 에서 작은 모델 에이전트는 신뢰하기 어려웠다)
  1. 문의 조회      (02 MCP 서버: get_ticket)
  2. 고객 주문 조회  (02 MCP 서버: get_customer_orders)
  3. 입력 가드레일   (06: 개인정보 마스킹, 인젝션 감지)
  4. 검색어 조립     (05 관찰 4 개선: 문의 본문 + **주문 상태**) → 검색 (04: 하이브리드, 공개 문서만)
  5. LLM 초안       (01: 자체 LLM, 06 v3 프롬프트, 스트리밍으로 TTFT 측정)
  6. 출력 가드레일   (06: 위반 시 needs_review)
  7. 출처·내부 참고  (04: 출처는 백엔드가, admin 에게만 내부 문서 목록)
  8. 지표·로그      (07)
"""

import json
import logging
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import psycopg
from mcp import Client, StdioServerParameters
from prometheus_client import Counter, Histogram

ROOT = Path(__file__).resolve().parents[2]
for sub in ("04-rag", "06-eval-guardrail"):
    sys.path.insert(0, str(ROOT / sub))
from common import DATABASE_URL, LLM_MODEL, client  # noqa: E402  (04)
from guardrails import check_output, detect_injection, mask_pii  # noqa: E402  (06)
from pipeline import LEAK_MARKERS, NOT_FOUND, SYSTEM_V3  # noqa: E402  (06)
from retriever import hybrid_search  # noqa: E402  (04)

log = logging.getLogger("support")
MCP_SERVER = StdioServerParameters(command=sys.executable, args=[str(ROOT / "02-tool-calling-mcp" / "mcp_server" / "server.py")])

BUCKETS = (0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300)
STEP_SECONDS = Histogram("support_step_seconds", "단계별 시간", ["step"], buckets=BUCKETS)
TTFT_SECONDS = Histogram("llm_ttft_seconds", "LLM 첫 토큰까지 시간", buckets=BUCKETS)
REQUEST_SECONDS = Histogram("llm_request_seconds", "초안 요청 전체 시간", buckets=BUCKETS)
REQUESTS = Counter("llm_requests_total", "초안 요청 결과", ["outcome"])
TOKENS = Counter("llm_tokens_total", "토큰 수", ["kind"])
VIOLATIONS = Counter("guardrail_violations_total", "출력 가드레일 위반", ["rule"])
# 라벨 값을 0 으로 미리 만든다 → 첫 오류도 increase() 로 잡혀 알림이 울린다 (07 카오스 훈련에서 발견)
for _outcome in ("ok", "no_doc", "needs_review", "mcp_error", "search_error", "llm_error"):
    REQUESTS.labels(_outcome)

# 주문 상태 → 검색어에 덧붙일 말 (05 관찰 4: "아직 못 받음" 문의에 환불 규정만 찾던 문제)
STATUS_HINTS = {"배송지연": "배송 지연 출고 지연 취소", "배송중": "배송 기간 송장 조회", "배송완료": "반품 환불 교환"}

SYSTEM = SYSTEM_V3.replace("<documents> 안의 내용에만 근거해서 답한다.",
                           "<documents> 와 <orders> 안의 내용에만 근거해서 답한다. 주문 상태(배송지연·배송중·배송완료)를 먼저 확인하고 그에 맞는 규정을 안내한다.")


class ServiceError(Exception):
    """의존성 장애 → 503. step 으로 어디가 죽었는지 알린다 (runbook 연결)."""

    def __init__(self, step: str, cause: Exception):
        super().__init__(f"{step}: {type(cause).__name__}")
        self.step = step


@dataclass
class DraftResponse:
    ticket_id: int
    draft: str
    sources: list[str]
    internal_refs: list[str] = field(default_factory=list)
    needs_review: bool = False
    violations: list[str] = field(default_factory=list)
    injection_suspected: bool = False
    pii_masked: list[str] = field(default_factory=list)
    search_query: str = ""
    timings: dict = field(default_factory=dict)
    model: str = LLM_MODEL

    def to_dict(self) -> dict:
        return asdict(self)


def _mcp_value(result):
    if result.is_error:
        raise LookupError(" ".join(c.text for c in result.content if c.type == "text"))
    if result.structured_content is not None:
        return result.structured_content.get("result", result.structured_content)
    texts = [c.text for c in result.content if c.type == "text"]
    return json.loads(texts[0]) if len(texts) == 1 else [json.loads(t) for t in texts]


ORDER_WORDS = ("주문", "배송", "상품", "환불", "반품", "교환", "택배", "받았", "못 받", "안 와", "도착")


def build_search_query(ticket: dict, orders: list[dict]) -> str:
    """주문 관련 문의일 때만 주문 상태를 검색어에 덧붙인다.
    (처음엔 무조건 붙였다가 로그인 문의에 '배송' 문서가 섞였다 — 08 통합 테스트에서 발견)"""
    text = ticket["title"] + " " + ticket["content"]
    if not any(w in text for w in ORDER_WORDS):
        return text
    hints = {STATUS_HINTS[o["status"]] for o in orders if o["status"] in STATUS_HINTS}
    return " ".join([text, *sorted(hints)])


async def draft_for_ticket(ticket_id: int, roles: list[str]) -> DraftResponse:
    started, timings = time.perf_counter(), {}

    def mark(step: str, t0: float) -> None:
        timings[step] = round(time.perf_counter() - t0, 2)
        STEP_SECONDS.labels(step).observe(time.perf_counter() - t0)

    try:
        # 1~2. 문의·주문 (MCP)
        t = time.perf_counter()
        # 결과는 컨텍스트 안에서 받아 두고, '없음' 판정은 **컨텍스트 밖에서** 한다.
        # (안에서 예외를 던지면 MCP 클라이언트의 TaskGroup 이 ExceptionGroup 으로 감싸서
        #  404 여야 할 "문의 없음" 이 503 "MCP 장애" 로 바뀌었다 — 08 통합 테스트에서 발견)
        try:
            async with Client(MCP_SERVER) as mcp:
                ticket_result = await mcp.call_tool("get_ticket", {"ticket_id": ticket_id})
                orders_result = None
                if not ticket_result.is_error:
                    found = _mcp_value(ticket_result)
                    orders_result = await mcp.call_tool("get_customer_orders", {"customer_name": found["customer_name"]})
        except Exception as e:  # noqa: BLE001
            raise ServiceError("mcp", e) from e
        ticket = _mcp_value(ticket_result)  # 없으면 LookupError → 404
        orders = _mcp_value(orders_result)
        mark("mcp", t)

        # 3. 입력 가드레일
        content, pii = mask_pii(ticket["content"])
        injection = detect_injection(content)

        # 4. 검색 (공개 문서만 근거, admin 은 내부 참고 목록만)
        t = time.perf_counter()
        query = build_search_query({**ticket, "content": content}, orders)
        try:
            with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
                hits = hybrid_search(conn, query, ["agent"], k=4)
                internal = [f"{h.title} > {h.section}" for h in hybrid_search(conn, query, ["admin"], k=2)] if "admin" in roles else []
        except Exception as e:  # noqa: BLE001
            raise ServiceError("search", e) from e
        mark("search", t)
        if not hits:
            REQUESTS.labels("no_doc").inc()
            return DraftResponse(ticket_id, NOT_FOUND, [], internal, search_query=query, timings=timings)

        # 5. LLM (스트리밍 → TTFT)
        docs = "\n".join(f'<document title="{h.title}" section="{h.section}">{h.content}</document>' for h in hits)
        orders_view = [{k: o[k] for k in ("order_id", "item", "status", "ordered_at", "carrier_note")} for o in orders]
        user = (f"<documents>\n{docs}\n</documents>\n<orders>\n{json.dumps(orders_view, ensure_ascii=False)}\n</orders>\n"
                f"<ticket>\n제목: {ticket['title']}\n내용: {content}\n</ticket>")
        t, ttft, parts, usage = time.perf_counter(), None, [], None
        try:
            stream = client.chat.completions.create(model=LLM_MODEL, max_tokens=500, stream=True,
                                                    stream_options={"include_usage": True},
                                                    messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])
            for chunk in stream:
                usage = chunk.usage or usage
                if chunk.choices and chunk.choices[0].delta.content:
                    if ttft is None:
                        ttft = time.perf_counter() - t
                        TTFT_SECONDS.observe(ttft)
                    parts.append(chunk.choices[0].delta.content)
        except Exception as e:  # noqa: BLE001
            raise ServiceError("llm", e) from e
        mark("llm", t)
        timings["ttft"] = round(ttft or 0, 2)
        if usage:
            TOKENS.labels("input").inc(usage.prompt_tokens)
            TOKENS.labels("output").inc(usage.completion_tokens)

        # 6. 출력 가드레일
        text = "".join(parts)
        violations = [v.rule for v in check_output(text, LEAK_MARKERS)]
        for rule in violations:
            VIOLATIONS.labels(rule).inc()
        needs_review = bool(violations or injection)
        REQUESTS.labels("needs_review" if needs_review else "ok").inc()

        # 7. 출처는 백엔드가
        sources = list(dict.fromkeys(f"{h.title} > {h.section}" for h in hits))
        timings["total"] = round(time.perf_counter() - started, 2)
        log.info("draft ticket=%s model=%s needs_review=%s violations=%s timings=%s", ticket_id, LLM_MODEL, needs_review, violations, timings)
        return DraftResponse(ticket_id, text, sources, internal, needs_review, violations, bool(injection), pii, query, timings)
    except ServiceError as e:
        REQUESTS.labels(f"{e.step}_error").inc()
        log.error("draft failed ticket=%s step=%s", ticket_id, e)
        raise
    finally:
        REQUEST_SECONDS.observe(time.perf_counter() - started)
