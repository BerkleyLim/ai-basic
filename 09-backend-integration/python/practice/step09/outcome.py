"""Step09 실습: 초안 요청 결과 → 지표 라벨 (llm_requests_total{outcome}) + 라벨 0 초기화 목록

배경: 07 알림 규칙 `increase(llm_requests_total{outcome=~"llm_error|search_error"}[2m]) > 0` 이 울리려면
      (1) 실패가 **올바른 라벨**로 세어져야 하고, (2) 그 라벨이 **기동 때부터 0 으로** 있어야 한다.
      라벨이 첫 오류 때 처음 생기면 시계열이 "없음 → 1" 이라 increase() 가 0 → 알림이 안 울린다 (07 카오스 훈련에서 실제로 겪음).
규칙 (outcome_of):
  1. SearchUnavailableError                                  → "search_error"  (임베딩·검색 SQL 실패, 503 stage=search)
  2. LlmUnavailableError, LlmServerError, AiResponseError    → "llm_error"     (다운·타임아웃 503, 서버 오류 502, 잘림·거절 422)
  3. 그 밖의 예외 (NotFoundError 404, BadRequestError 400, 처음 보는 예외) → None = **세지 않는다**
     (사용자 오류는 서비스 장애가 아니다. 오타 난 문의 번호로 새벽에 장애 알림이 울리면 안 된다)
  4. 결과(DraftResult): model 이 "" (LLM 을 안 불렀다 = 근거 문서 없음·관련성 문턱 미만) → "no_doc"
     — needs_review 가 True 여도 no_doc 이 먼저 (인젝션 의심 문의라도 LLM 출력이 없으니)
  5. needs_review 면 "needs_review", 아니면 "ok"
ALL_OUTCOMES: 위에서 나올 수 있는 라벨 전부, 이 순서로 — ok, no_doc, needs_review, search_error, llm_error
  (08 의 mcp_error 는 없다: 이 앱은 문의·주문을 MCP 가 아니라 자기 DB 에서 읽는다)

할 일: TODO 를 채워서 tests/test_step09_outcome.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step09_outcome.py
막히면: solutions/step09/outcome.py
완성본: python/support-assistant/app/ops/metrics.py 의 outcome_of, ALL_OUTCOMES
"""

from dataclasses import dataclass


# 앱의 예외 자리 (완성본은 app/common/errors.py, app/ai/errors.py). 연습장은 앱을 import 하지 않는다
class NotFoundError(Exception): ...
class BadRequestError(Exception): ...
class SearchUnavailableError(Exception): ...
class LlmUnavailableError(Exception): ...
class LlmServerError(Exception): ...
class AiResponseError(Exception): ...


@dataclass(frozen=True)
class DraftResult:
    """초안 응답에서 라벨을 정하는 데 필요한 것만 (완성본은 DraftResponse 의 model, needsReview)."""
    model: str            # LLM 을 안 불렀으면 ""
    needs_review: bool


# TODO 1: 라벨 0 초기화에 쓸 목록 (위 순서대로 5개)
ALL_OUTCOMES: tuple[str, ...] = ()


def outcome_of(x: DraftResult | BaseException) -> str | None:
    # TODO 2: 예외면 — 검색 실패 / LLM 쪽 실패 3종 / 그 밖(None). isinstance(x, (A, B, C)) 로 여러 개를 한 번에
    # TODO 3: 결과면 — model 이 비었나(no_doc) → needs_review → ok 순서
    raise NotImplementedError("TODO")
