"""공통 예외 + 예외 → HTTP 응답 변환 (Spring 의 @RestControllerAdvice + ProblemDetail).

서비스 코드는 HTTP 를 모르고 예외만 던진다. 상태 코드는 여기 한 곳에서 정한다.
"""

import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.ai.errors import (EmbeddingDimensionError, EmbeddingServerError, EmbeddingUnavailableError, LlmServerError,
                           LlmUnavailableError)

log = logging.getLogger(__name__)


class NotFoundError(Exception):
    """조회 대상 없음 → 404"""


class BadRequestError(Exception):
    """요청 값이 규칙에 안 맞음 → 400 (step06 문서 등록: accessRole 은 agent|admin, 빈 본문 금지)"""


class AiResponseError(Exception):
    """AI 응답을 쓸 수 없음 (잘림, 거절, 분류 JSON 깨짐) → 422"""


class SearchUnavailableError(Exception):
    """step07: 문서 검색 실패 (질문 임베딩 또는 검색 SQL) → 503 + stage="search" (08 의 search_error).
    검색이 죽었는데 근거 없이 LLM 을 부르면 지어낸 답이 나간다 → 초안을 만들지 않고 멈춘다."""


def problem(status: int, title: str, detail: str, **extra) -> JSONResponse:
    """RFC 9457 Problem Details 모양 (Spring ProblemDetail 과 같은 필드). extra = 확장 필드 (step06: stage)."""
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={"type": "about:blank", "title": title, "status": status, "detail": detail, **extra},
    )


# SSE 스트림처럼 HTTP 상태를 못 바꾸는 곳에서 쓰는 사용자용 문구 (step02)
UNAVAILABLE_MESSAGE = "AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요."
SERVER_ERROR_MESSAGE = "AI 서비스 오류입니다."
SEARCH_UNAVAILABLE_MESSAGE = "문서 검색을 할 수 없습니다. 잠시 후 다시 시도해주세요."
DB_UNAVAILABLE_MESSAGE = "DB 에 연결할 수 없습니다. 잠시 후 다시 시도해주세요."


def validation_problem(errors: list[dict]) -> JSONResponse:
    """FastAPI 기본 422 {"detail": [{loc, msg, type}]} → 세 언어 공통 400 Problem Details (step10 에서 통일).

    화면을 붙여 보니 검증 오류만 세 언어 모양이 달랐다 (Python 422 + detail 배열, Node 400 + errors, Spring Boot 기본 JSON).
    Node(zod) 모양으로 맞춘다: 400 + detail "Invalid request content." + errors[{field, message}].
    JSON 이 아닌 본문·경로 변수 타입 오류는 Node·Spring 과 같은 문구의 detail 한 줄.
    """
    if any(e.get("type") == "json_invalid" for e in errors):
        return problem(400, "Bad Request", "요청 본문이 올바른 JSON 이 아닙니다.")
    for e in errors:
        if e.get("loc", ())[:1] == ("path",):     # /tickets/abc — 이 앱의 경로 변수는 모두 양의 정수 id
            return problem(400, "Bad Request", f"{e['loc'][-1]} 는 양의 정수여야 합니다: {e.get('input')}")
    fields = [{
        # loc 첫 칸(body/query/header)은 위치라서 뺀다: ("body", "customerName") → "customerName"
        "field": ".".join(str(p) for p in e.get("loc", ())[1:]) or str(e.get("loc", ("",))[0]),
        # 우리 validator 의 ValueError 는 Pydantic 이 "Value error, " 를 붙인다 → 떼서 Spring·Node 와 같은 문구로
        "message": str(e.get("msg", "")).removeprefix("Value error, "),
    } for e in errors]
    return problem(400, "Bad Request", "Invalid request content.", errors=fields)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation(_: Request, e: RequestValidationError):
        return validation_problem(list(e.errors()))

    @app.exception_handler(NotFoundError)
    async def not_found(_: Request, e: NotFoundError):
        return problem(404, "Not Found", str(e))

    @app.exception_handler(BadRequestError)
    async def bad_request(_: Request, e: BadRequestError):
        return problem(400, "Bad Request", str(e))

    @app.exception_handler(AiResponseError)
    async def ai_response(_: Request, e: AiResponseError):
        return problem(422, "Unprocessable Content", str(e))

    # ---- 자체 LLM (step01b) ----

    @app.exception_handler(LlmUnavailableError)
    async def llm_unavailable(_: Request, e: LlmUnavailableError):
        # 운영에서 가장 흔한 장애: 서버 다운 / 타임아웃
        log.error("%s (ollama serve / vLLM 컨테이너 상태 확인)", e)
        return problem(503, "Service Unavailable", UNAVAILABLE_MESSAGE)

    @app.exception_handler(LlmServerError)
    async def llm_server(_: Request, e: LlmServerError):
        # 모델 이름 틀림(404), 서버 내부 오류(500) 등
        log.error("LLM 서버 오류 status=%s body=%s", e.status_code, e)
        return problem(502, "Bad Gateway", SERVER_ERROR_MESSAGE)

    # ---- 임베딩 (step06). stage="embedding" = 어느 단계가 죽었는지 (DESIGN 5: 임베딩 장애 = 검색 장애) ----

    @app.exception_handler(EmbeddingUnavailableError)
    async def embedding_unavailable(_: Request, e: EmbeddingUnavailableError):
        log.error("%s (ollama serve / 임베딩 서버 상태 확인, ollama pull bge-m3)", e)
        return problem(503, "Service Unavailable", "임베딩 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.",
                       stage="embedding")

    @app.exception_handler(EmbeddingServerError)
    async def embedding_server(_: Request, e: EmbeddingServerError):
        log.error("임베딩 서버 오류 status=%s body=%s", e.status_code, e)
        return problem(502, "Bad Gateway", "임베딩 서비스 오류입니다.", stage="embedding")

    @app.exception_handler(EmbeddingDimensionError)
    async def embedding_dimension(_: Request, e: EmbeddingDimensionError):
        log.error("%s", e)
        return problem(500, "Internal Server Error", str(e), stage="embedding")

    # ---- 문서 검색 (step07). 임베딩이 원인이어도 "검색 단계" 로 묶는다 (초안 요청 입장에서는 검색이 죽은 것) ----

    @app.exception_handler(SearchUnavailableError)
    async def search_unavailable(_: Request, e: SearchUnavailableError):
        log.error("문서 검색 실패: %s (임베딩 서버·DB 상태 확인)", e)
        return problem(503, "Service Unavailable", SEARCH_UNAVAILABLE_MESSAGE, stage="search")

    # ---- DB (step10 후속). 운영 중 DB 가 죽었을 때 세 언어 같은 모양: 503 + stage="db" ----
    # 전에는 Python 이 text/plain "Internal Server Error"(500), Node 는 500 Problem Details,
    # Spring 은 Boot 기본 JSON(500) 을 **36초 뒤에** 줬다 (Hikari 연결 대기 기본 30초) — 실측.
    # 500 = "우리 코드 버그", 503 = "의존성이 잠깐 없음, 다시 시도" → 화면·LB·재시도 정책이 둘을 구분한다.

    @app.exception_handler(psycopg.OperationalError)
    async def db_unavailable(_: Request, e: psycopg.OperationalError):
        # 연결 거부·DNS 실패·연결 시간 초과(connect_timeout=5)·서버 종료(57P01) 가 모두 OperationalError
        log.error("DB 연결 실패: %s (docker compose ps, DB 컨테이너·네트워크 확인)", str(e).splitlines()[0] if str(e) else e)
        return problem(503, "Service Unavailable", DB_UNAVAILABLE_MESSAGE, stage="db")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, e: Exception):
        # 처리 못 한 예외도 Problem Details 로 (FastAPI 기본은 text/plain "Internal Server Error")
        # 스택은 로그에만 — 응답에 넣으면 내부 구조가 고객 화면에 보인다
        log.exception("처리하지 못한 오류 %s %s", request.method, request.url.path)
        return problem(500, "Internal Server Error", "서버 오류입니다.")
