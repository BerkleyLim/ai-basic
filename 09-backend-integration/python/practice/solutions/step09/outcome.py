"""[정답] Step09 실습: 초안 요청 결과 → 지표 라벨 (llm_requests_total{outcome}) + 라벨 0 초기화 목록

규칙 (outcome_of):
  1. SearchUnavailableError                                  → "search_error"
  2. LlmUnavailableError, LlmServerError, AiResponseError    → "llm_error"
  3. 그 밖의 예외 (404, 400, 처음 보는 예외)                  → None (세지 않는다)
  4. model 이 "" → "no_doc" (needs_review 보다 먼저)
  5. needs_review → "needs_review", 아니면 "ok"

실행 (practice 폴더에서):  PRACTICE_SOLUTIONS=1 python -m pytest tests/test_step09_outcome.py
완성본: python/support-assistant/app/ops/metrics.py 의 outcome_of, ALL_OUTCOMES
"""

from dataclasses import dataclass


class NotFoundError(Exception): ...
class BadRequestError(Exception): ...
class SearchUnavailableError(Exception): ...
class LlmUnavailableError(Exception): ...
class LlmServerError(Exception): ...
class AiResponseError(Exception): ...


@dataclass(frozen=True)
class DraftResult:
    model: str
    needs_review: bool


ALL_OUTCOMES: tuple[str, ...] = ("ok", "no_doc", "needs_review", "search_error", "llm_error")


def outcome_of(x: DraftResult | BaseException) -> str | None:
    if isinstance(x, SearchUnavailableError):
        return "search_error"
    if isinstance(x, (LlmUnavailableError, LlmServerError, AiResponseError)):
        return "llm_error"
    if isinstance(x, BaseException):
        return None
    if not x.model:
        return "no_doc"
    return "needs_review" if x.needs_review else "ok"
