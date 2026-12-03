"""Step09 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
결과 하나 → 지표 라벨 하나. 07 알림 규칙(alerts.yml)이 이 라벨 이름을 그대로 쓴다."""

from step09.outcome import (ALL_OUTCOMES, AiResponseError, BadRequestError, DraftResult, LlmServerError,
                            LlmUnavailableError, NotFoundError, SearchUnavailableError, outcome_of)


def test_ALL_OUTCOMES_는_다섯_라벨_이_순서로_mcp_error_없음():
    assert ALL_OUTCOMES == ("ok", "no_doc", "needs_review", "search_error", "llm_error")


def test_정상_초안은_ok_검토_필요는_needs_review():
    assert outcome_of(DraftResult(model="qwen2.5:7b", needs_review=False)) == "ok"
    assert outcome_of(DraftResult(model="qwen2.5:7b", needs_review=True)) == "needs_review"


def test_LLM_을_안_불렀으면_no_doc_needs_review_보다_먼저():
    assert outcome_of(DraftResult(model="", needs_review=False)) == "no_doc"
    assert outcome_of(DraftResult(model="", needs_review=True)) == "no_doc"     # 인젝션 의심 + 범위 밖 질문


def test_검색_실패는_search_error():
    assert outcome_of(SearchUnavailableError("EmbeddingUnavailableError: 연결 거부")) == "search_error"


def test_LLM_쪽_실패_세_가지는_모두_llm_error():
    assert outcome_of(LlmUnavailableError("타임아웃")) == "llm_error"     # 503
    assert outcome_of(LlmServerError("model not found")) == "llm_error"   # 502
    assert outcome_of(AiResponseError("길이 제한으로 잘림")) == "llm_error"   # 422


def test_사용자_오류와_처음_보는_예외는_세지_않는다():
    assert outcome_of(NotFoundError("id=999")) is None      # 404
    assert outcome_of(BadRequestError("X-User-Role")) is None   # 400
    assert outcome_of(ValueError("?")) is None


def test_라벨_0_초기화_후_실제로_세어_보기():
    # 앱 기동 = 모든 라벨 0. 이후 요청 6건 → 나온 라벨은 모두 미리 만든 목록 안에 있어야 한다 (없던 라벨이 새로 생기면 안 됨)
    counter = {o: 0 for o in ALL_OUTCOMES}
    events = [DraftResult("m", False), SearchUnavailableError(), NotFoundError(), DraftResult("", True),
              LlmUnavailableError(), DraftResult("m", True)]
    for e in events:
        label = outcome_of(e)
        if label is not None:
            assert label in counter
            counter[label] += 1
    assert counter == {"ok": 1, "no_doc": 1, "needs_review": 1, "search_error": 1, "llm_error": 1}
