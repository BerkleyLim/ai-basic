"""AI 기능 API (Spring 의 AssistantController). 기존 ticket/router.py 는 건드리지 않고 옆에 붙인다."""

import logging
from collections.abc import Generator, Iterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.ai.errors import LlmServerError, LlmUnavailableError
from app.assistant.classify.models import ClassificationResponse
from app.assistant.classify.service import ClassificationService
from app.assistant.models import DraftResponse
from app.assistant.service import AssistantService
from app.assistant.sse import sse_event
from app.common.errors import (SEARCH_UNAVAILABLE_MESSAGE, SERVER_ERROR_MESSAGE, UNAVAILABLE_MESSAGE, AiResponseError,
                               NotFoundError, SearchUnavailableError)
from app.common.roles import user_role
from app.dependencies import get_assistant_service, get_classification_service

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/tickets/{ticket_id}/classify")
def classify(ticket_id: int, service: ClassificationService = Depends(get_classification_service)) -> ClassificationResponse:
    """step03: 문의 자동 분류 (카테고리·긴급도·근거) → 저장"""
    return service.classify(ticket_id)


@router.get("/tickets/{ticket_id}/classification")
def classification(ticket_id: int, service: ClassificationService = Depends(get_classification_service)) -> ClassificationResponse:
    """step03: 저장된 분류 결과 조회 (LLM 안 부름)"""
    return service.get(ticket_id)


@router.post("/tickets/{ticket_id}/draft")
def draft(ticket_id: int, role: str = Depends(user_role),
          service: AssistantService = Depends(get_assistant_service)) -> DraftResponse:
    """step01: "답변 초안 만들기" (한 번에). step07: 문서 검색 근거 + sources. step08: 가드레일 → needsReview.
    X-User-Role: admin 이면 internalRefs (상담원 전용 내부 참고) — 연습용 헤더, 운영은 인증 토큰의 권한"""
    return service.draft(ticket_id, role)


@router.post("/tickets/{ticket_id}/draft/stream")
def stream_draft(ticket_id: int, role: str = Depends(user_role),
                 service: AssistantService = Depends(get_assistant_service)) -> StreamingResponse:
    """step02: 같은 기능을 SSE 로.
        event: token  data: 글자 조각        (여러 번)
        event: done   data: {"model", "inputTokens", "outputTokens", "orderFacts", "sources", "searchQuery", "internalRefs"}
                            (= DraftResponse 에서 ticketId·draft 를 뺀 것, 세 언어 같은 모양. step07 에서 맞춤)
                            step08: + "needsReview", "violations", "piiMasked", "injectionSuspected"
                            (가드레일은 토큰을 다 보낸 뒤 전체 텍스트로 검사 → 결과는 done 에서야 알 수 있다)
        event: error  data: {"message": "..."} (이미 200 으로 응답을 시작했으므로 HTTP 상태 대신 이벤트로)
                            검색 실패면 {"message": ..., "stage": "search"}

    StreamingResponse 에 **동기 제너레이터**를 넘기면 Starlette 가 next() 를 스레드 풀에서 하나씩 부른다
    → 이벤트 루프는 안 막히지만, 스트림 하나가 생성 내내 스레드 하나를 쓴다 (Spring 이 가상 스레드를 쓴 이유와 같은 고민).
    """
    return StreamingResponse(
        _events(ticket_id, role, service),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},   # 프록시(nginx) 버퍼링 끄기
    )


def _events(ticket_id: int, role: str, service: AssistantService) -> Iterator[str]:
    try:
        result = yield from _token_events(service.stream_draft(ticket_id, role))
        # 세 언어 같은 모양: DraftResponse 에서 ticketId·draft 만 뺀 것
        yield sse_event("done", result.model_dump(exclude={"ticketId", "draft"}))
    except GeneratorExit:
        # 클라이언트가 끊김 (화면 닫기, 취소) → 제너레이터가 닫힌다. 안쪽 httpx 스트림도 with 블록으로 닫힌다.
        log.info("stream client disconnected ticket=%s", ticket_id)
        raise
    except SearchUnavailableError as e:
        log.warning("stream failed ticket=%s stage=search error=%s", ticket_id, e)
        yield sse_event("error", {"message": SEARCH_UNAVAILABLE_MESSAGE, "stage": "search"})
    except (NotFoundError, LlmUnavailableError, LlmServerError, AiResponseError) as e:
        log.warning("stream failed ticket=%s error=%s", ticket_id, e)
        yield sse_event("error", {"message": _user_message(e)})
    except Exception:
        log.exception("stream failed ticket=%s", ticket_id)
        yield sse_event("error", {"message": "초안 생성 중 오류가 발생했습니다."})


def _token_events(tokens: Generator[str, None, DraftResponse]) -> Generator[str, None, DraftResponse]:
    """조각마다 token 이벤트를 내보내고, 안쪽 제너레이터의 return 값(DraftResponse)을 그대로 돌려준다."""
    try:
        while True:
            try:
                token = next(tokens)
            except StopIteration as stop:
                return stop.value
            yield sse_event("token", token)
    finally:
        tokens.close()   # 중간에 끊겨도 안쪽(httpx 스트림)까지 확실히 닫는다. 이미 끝났으면 아무 일 없음


def _user_message(e: Exception) -> str:
    if isinstance(e, LlmUnavailableError):
        return UNAVAILABLE_MESSAGE
    if isinstance(e, LlmServerError):
        return SERVER_ERROR_MESSAGE
    return str(e)   # NotFound, AiResponse 는 메시지 그대로
