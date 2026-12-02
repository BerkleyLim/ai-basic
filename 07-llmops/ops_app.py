"""
운영용 답변 초안 API — 06 의 v2 파이프라인에 **지표·헬스체크·스트리밍**을 붙인 것

배우는 것 (AI 서비스 운영의 기본 계측)
- /metrics  : Prometheus 가 긁어 가는 지표 (Spring Actuator /actuator/prometheus 같은 것)
    llm_request_seconds      — 요청 전체 시간 (histogram → p50/p95/p99)
    llm_ttft_seconds         — 첫 토큰까지 시간 (스트리밍으로 측정). 사용자가 "느리다" 고 느끼는 지점
    llm_tokens_total{kind}   — 입력/출력 토큰 수 → tokens/s, GPU 용량 계획
    llm_requests_total{outcome} — ok / no_doc / needs_review / llm_error / search_error
    rag_search_seconds       — 검색(임베딩 + pgvector) 시간
    guardrail_violations_total{rule} — 출력 가드레일 위반
    llm_inflight_requests    — 지금 처리 중인 요청 수 (밀림 감지)
- /health   : 진짜로 의존성을 확인한다 (Ollama 응답, DB SELECT 1) → 하나라도 죽으면 503
- LLM 장애는 503 으로 빠르게 (연결 타임아웃 짧게), 로그에 원인 한 줄

실행: uvicorn ops_app:app --app-dir 07-llmops --port 8002
확인: curl -s localhost:8002/health ; curl -s localhost:8002/metrics | grep llm_
"""

import logging
import os
import sys
import time
from pathlib import Path

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "06-eval-guardrail"))
import pipeline  # noqa: E402  (04-rag 경로도 추가된다)
from common import DATABASE_URL, LLM_MODEL, client  # noqa: E402
from guardrails import check_output, mask_pii  # noqa: E402
from retriever import hybrid_search, vector_search  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ops")
OLLAMA_BASE = os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")

# ── 지표 정의 (이름·단위·라벨은 운영 대시보드와 알림의 계약이다) ──────────
BUCKETS = (0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300)
REQUEST_SECONDS = Histogram("llm_request_seconds", "초안 요청 전체 시간", buckets=BUCKETS)
TTFT_SECONDS = Histogram("llm_ttft_seconds", "LLM 첫 토큰까지 시간", buckets=BUCKETS)
SEARCH_SECONDS = Histogram("rag_search_seconds", "검색 시간 (임베딩 + pgvector)", buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30))
TOKENS = Counter("llm_tokens_total", "토큰 수", ["kind"])           # kind = input / output
REQUESTS = Counter("llm_requests_total", "초안 요청 결과", ["outcome"])  # ok / no_doc / needs_review / llm_error / search_error
VIOLATIONS = Counter("guardrail_violations_total", "출력 가드레일 위반", ["rule"])
INFLIGHT = Gauge("llm_inflight_requests", "처리 중인 요청 수")
MODEL_INFO = Gauge("llm_model_info", "현재 서빙 모델 (값은 항상 1)", ["model"])
MODEL_INFO.labels(LLM_MODEL).set(1)
# 라벨 값을 미리 0 으로 만들어 둔다. 안 그러면 첫 오류 때 시계열이 1 로 "처음 등장" 해서
# increase() 가 0 으로 계산되고 **알림이 안 울린다** (카오스 훈련에서 실제로 겪음)
for _outcome in ("ok", "no_doc", "needs_review", "llm_error", "search_error"):
    REQUESTS.labels(_outcome)

app = FastAPI(title="고객지원 AI 초안 API (운영 계측)")


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
def health() -> JSONResponse:
    """의존성 헬스체크. 로드밸런서·k8s readiness 가 이걸 본다."""
    checks = {}
    try:
        r = httpx.get(f"{OLLAMA_BASE}/api/version", timeout=3)
        checks["llm"] = f"ok ({r.json().get('version')})"
    except Exception as e:  # noqa: BLE001
        checks["llm"] = f"down: {type(e).__name__}"
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
            n = conn.execute("SELECT count(*) FROM rag.chunks").fetchone()[0]
        checks["db"] = f"ok (chunks={n})"
    except Exception as e:  # noqa: BLE001
        checks["db"] = f"down: {type(e).__name__}"
    healthy = all(v.startswith("ok") for v in checks.values())
    return JSONResponse({"status": "UP" if healthy else "DOWN", "model": LLM_MODEL, "checks": checks}, status_code=200 if healthy else 503)


@app.post("/assistant/draft")
def draft(req: AskRequest) -> dict:
    started = time.perf_counter()
    INFLIGHT.inc()
    try:
        question, pii = mask_pii(req.question)
        # 검색 단계: 질문 임베딩도 같은 Ollama 를 쓴다 → LLM 서버가 죽으면 **검색이 먼저** 실패한다
        try:
            with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
                t = time.perf_counter()
                best = vector_search(conn, question, ["agent"], k=1)
                if not best or best[0].score < pipeline.MIN_SIMILARITY:
                    SEARCH_SECONDS.observe(time.perf_counter() - t)
                    REQUESTS.labels("no_doc").inc()
                    return {"draft": pipeline.NOT_FOUND, "sources": [], "outcome": "no_doc"}
                hits = hybrid_search(conn, question, ["agent"], k=4)
                SEARCH_SECONDS.observe(time.perf_counter() - t)
        except Exception as e:  # noqa: BLE001  — 임베딩 서버 다운, DB 다운
            REQUESTS.labels("search_error").inc()
            log.error("search error err=%s (임베딩 서버 / DB 상태 확인)", type(e).__name__)
            raise HTTPException(503, "문서 검색을 할 수 없습니다. 잠시 후 다시 시도해 주세요.") from e

        # 스트리밍으로 호출해야 TTFT 를 잴 수 있다 (사용자 화면에 글자가 처음 뜨는 시점)
        t = time.perf_counter()
        ttft, parts, usage = None, [], None
        try:
            stream = client.chat.completions.create(
                model=LLM_MODEL, max_tokens=400, stream=True, stream_options={"include_usage": True},
                messages=[{"role": "system", "content": pipeline.SYSTEM_V2}, {"role": "user", "content": pipeline._prompt(question, hits)}],
                timeout=httpx.Timeout(300, connect=3),
            )
            for chunk in stream:
                if chunk.usage:
                    usage = chunk.usage
                if chunk.choices and chunk.choices[0].delta.content:
                    if ttft is None:
                        ttft = time.perf_counter() - t
                        TTFT_SECONDS.observe(ttft)
                    parts.append(chunk.choices[0].delta.content)
        except Exception as e:  # noqa: BLE001
            REQUESTS.labels("llm_error").inc()
            log.error("llm error model=%s err=%s (ollama serve / vLLM 상태 확인)", LLM_MODEL, type(e).__name__)
            raise HTTPException(503, "AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.") from e

        text = "".join(parts)
        if usage:
            TOKENS.labels("input").inc(usage.prompt_tokens)
            TOKENS.labels("output").inc(usage.completion_tokens)
        violations = check_output(text, pipeline.LEAK_MARKERS)
        for v in violations:
            VIOLATIONS.labels(v.rule).inc()
        outcome = "needs_review" if violations else "ok"
        REQUESTS.labels(outcome).inc()
        elapsed = time.perf_counter() - started
        log.info("draft model=%s outcome=%s ttft=%.2fs total=%.2fs in=%s out=%s pii=%s violations=%s",
                 LLM_MODEL, outcome, ttft or -1, elapsed, getattr(usage, "prompt_tokens", "?"),
                 getattr(usage, "completion_tokens", "?"), pii, [v.rule for v in violations])
        return {"draft": text, "sources": [f"{h.title} > {h.section}" for h in hits], "outcome": outcome,
                "violations": [v.rule for v in violations], "ttft_sec": round(ttft or 0, 2), "total_sec": round(elapsed, 2)}
    finally:
        REQUEST_SECONDS.observe(time.perf_counter() - started)
        INFLIGHT.dec()
