package practice.step09;

import org.junit.jupiter.api.Test;
import practice.step09.DraftOutcomes.*;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Step09 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 라벨 이름은 08 Python · 07 alerts.yml 과 글자까지 같아야 한다 (그래야 알림 규칙을 그대로 쓴다).
 */
class DraftOutcomesTest {

    @Test
    void LLM_초안은_ok_또는_needs_review() {
        assertThat(DraftOutcomes.outcomeOf(new DraftResult("qwen2.5:7b", false), null)).isEqualTo("ok");
        assertThat(DraftOutcomes.outcomeOf(new DraftResult("qwen2.5:7b", true), null)).isEqualTo("needs_review");
    }

    @Test
    void LLM_을_안_불렀으면_no_doc_검토표시가_있어도() {
        assertThat(DraftOutcomes.outcomeOf(new DraftResult("", false), null)).isEqualTo("no_doc");
        assertThat(DraftOutcomes.outcomeOf(new DraftResult(null, false), null)).isEqualTo("no_doc");
        assertThat(DraftOutcomes.outcomeOf(new DraftResult("", true), null)).isEqualTo("no_doc");   // 인젝션 의심 + 문서 없음
    }

    @Test
    void 검색_단계_실패는_search_error() {
        assertThat(DraftOutcomes.outcomeOf(null, new SearchUnavailableException("임베딩 서버 연결 실패"))).isEqualTo("search_error");
    }

    @Test
    void LLM_단계_실패는_모두_llm_error() {
        assertThat(DraftOutcomes.outcomeOf(null, new LlmUnavailableException("연결 실패"))).isEqualTo("llm_error");
        assertThat(DraftOutcomes.outcomeOf(null, new LlmServerException("모델 없음 404"))).isEqualTo("llm_error");
        assertThat(DraftOutcomes.outcomeOf(null, new AiResponseException("길이 제한으로 잘림"))).isEqualTo("llm_error");
    }

    @Test
    void 사용자_오류와_모르는_예외는_세지_않는다() {
        assertThat(DraftOutcomes.outcomeOf(null, new NotFoundException("문의 없음"))).isNull();
        assertThat(DraftOutcomes.outcomeOf(null, new BadRequestException("역할 헤더"))).isNull();
        assertThat(DraftOutcomes.outcomeOf(null, new IllegalStateException("화면 닫힘"))).isNull();
    }

    @Test
    void 모든_라벨_목록과_기동_직후_0_줄() {
        assertThat(DraftOutcomes.ALL_OUTCOMES).containsExactly("ok", "no_doc", "needs_review", "search_error", "llm_error");
        assertThat(DraftOutcomes.zeroLines()).hasSize(5)
                .contains("llm_requests_total{outcome=\"search_error\"} 0.0")
                .first().isEqualTo("llm_requests_total{outcome=\"ok\"} 0.0");
    }

    @Test
    void outcomeOf_가_내는_값은_전부_ALL_OUTCOMES_안에() {
        var produced = java.util.stream.Stream.of(
                DraftOutcomes.outcomeOf(new DraftResult("m", false), null),
                DraftOutcomes.outcomeOf(new DraftResult("m", true), null),
                DraftOutcomes.outcomeOf(new DraftResult("", false), null),
                DraftOutcomes.outcomeOf(null, new SearchUnavailableException("x")),
                DraftOutcomes.outcomeOf(null, new LlmUnavailableException("x"))).toList();
        assertThat(DraftOutcomes.ALL_OUTCOMES).containsAll(produced);   // 0 초기화 안 된 라벨이 생기면 알림이 첫 장애를 놓친다
    }
}
