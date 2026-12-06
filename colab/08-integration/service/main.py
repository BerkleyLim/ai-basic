"""
08 통합 서비스 API — 고객지원 AI 답변 초안 (FastAPI)

  POST /tickets/{ticket_id}/draft   → 초안 + 출처 + needs_review + 단계별 시간
  GET  /health                      → LLM · DB · MCP 서버 확인 (하나라도 죽으면 503)
  GET  /metrics                     → Prometheus 지표

시작할 때 rag.chunks 가 비어 있으면 04 의 문서 등록(ingest)을 자동 실행한다 (새 DB 에서도 바로 동작).

실행 (로컬):  uvicorn main:app --app-dir 08-integration/service --port 8010
실행 (Docker): docker compose -f 08-integration/docker-compose.yml up -d --build
"""

import importlib
import logging
import os
import sys
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse
from mcp import Client
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

import support_service as svc

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("main")
OLLAMA_BASE = os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")


def ensure_documents() -> None:
    """DB 에 문서가 없으면 04 의 등록 파이프라인을 돌린다 (스키마 생성 포함)."""
    try:
        with psycopg.connect(svc.DATABASE_URL, connect_timeout=5) as conn:
            exists = conn.execute("SELECT to_regclass('rag.chunks') IS NOT NULL").fetchone()[0]
            count = conn.execute("SELECT count(*) FROM rag.chunks").fetchone()[0] if exists else 0
            if count == 0:
                log.info("rag.chunks 가 비어 있음 → 문서 등록 실행")
                ingest = importlib.import_module("02_ingest")  # 04-rag/02_ingest.py
                n = ingest.ingest(conn)
                log.info("문서 등록 완료: 조각 %s개", n)
            else:
                log.info("문서 %s조각 있음", count)
    except Exception as e:  # noqa: BLE001 — 시작은 막지 않는다. /health 가 DOWN 으로 보고한다
        log.error("문서 확인/등록 실패: %s (DB·임베딩 서버 확인)", e)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_documents()
    yield


app = FastAPI(title="고객지원 AI 답변 초안 (08 통합)", lifespan=lifespan)


@app.post("/tickets/{ticket_id}/draft")
async def draft(ticket_id: int, x_roles: str = Header(default="agent")) -> dict:
    # ⚠️ 권한을 헤더로 받는 건 실습용. 실제로는 인증(로그인 세션·JWT)에서 꺼낸다.
    roles = [r.strip() for r in x_roles.split(",") if r.strip()]
    try:
        return (await svc.draft_for_ticket(ticket_id, roles)).to_dict()
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except svc.ServiceError as e:
        messages = {"mcp": "문의·주문 조회 서버", "search": "문서 검색(DB·임베딩)", "llm": "AI 서버"}
        raise HTTPException(503, f"{messages.get(e.step, e.step)}에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.") from e


@app.get("/health")
async def health() -> JSONResponse:
    checks = {}
    try:
        r = httpx.get(f"{OLLAMA_BASE}/api/version", timeout=3)
        checks["llm"] = f"ok ({r.json().get('version')}, {svc.LLM_MODEL})"
    except Exception as e:  # noqa: BLE001
        checks["llm"] = f"down: {type(e).__name__}"
    try:
        with psycopg.connect(svc.DATABASE_URL, connect_timeout=3) as conn:
            checks["db"] = f"ok (chunks={conn.execute('SELECT count(*) FROM rag.chunks').fetchone()[0]})"
    except Exception as e:  # noqa: BLE001
        checks["db"] = f"down: {type(e).__name__}"
    try:
        async with Client(svc.MCP_SERVER) as mcp:
            checks["mcp"] = f"ok (tools={len((await mcp.list_tools()).tools)})"
    except Exception as e:  # noqa: BLE001
        checks["mcp"] = f"down: {type(e).__name__}"
    healthy = all(v.startswith("ok") for v in checks.values())
    return JSONResponse({"status": "UP" if healthy else "DOWN", "checks": checks}, status_code=200 if healthy else 503)


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8010")))
    sys.exit(0)
