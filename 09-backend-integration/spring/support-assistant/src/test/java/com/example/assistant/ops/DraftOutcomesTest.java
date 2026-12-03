package com.example.assistant.ops;

import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.example.assistant.assistant.AssistantDto;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.common.BadRequestException;
import com.example.assistant.common.NotFoundException;
import com.example.assistant.rag.search.SearchUnavailableException;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step09: 결과/예외 → outcome 라벨 (연습장 step09 와 같은 규칙) */
class DraftOutcomesTest {

    private static AssistantDto.DraftResponse response(String model, boolean needsReview) {
        return new AssistantDto.DraftResponse(1L, "초안", model, 1, 1, List.of(), "q", List.of(), List.of(),
                needsReview, List.of(), List.of(), false);
    }

    @Test
    void 성공_응답() {
        assertThat(DraftOutcomes.outcomeOf(response("qwen2.5:7b", false), null)).isEqualTo("ok");
        assertThat(DraftOutcomes.outcomeOf(response("qwen2.5:7b", true), null)).isEqualTo("needs_review");
        assertThat(DraftOutcomes.outcomeOf(response("", false), null)).isEqualTo("no_doc");
        assertThat(DraftOutcomes.outcomeOf(response("", true), null)).isEqualTo("no_doc");   // 인젝션 의심이어도 LLM 안 불렀으면 no_doc
    }

    @Test
    void 장애() {
        assertThat(DraftOutcomes.outcomeOf(null, new SearchUnavailableException("x", null))).isEqualTo("search_error");
        assertThat(DraftOutcomes.outcomeOf(null, new LlmUnavailableException("x", null))).isEqualTo("llm_error");
        assertThat(DraftOutcomes.outcomeOf(null, new LlmServerException(500, "x", null))).isEqualTo("llm_error");
        assertThat(DraftOutcomes.outcomeOf(null, new AiResponseException("잘림"))).isEqualTo("llm_error");
    }

    @Test
    void 사용자_오류는_세지_않는다() {
        assertThat(DraftOutcomes.outcomeOf(null, new NotFoundException("없음"))).isNull();
        assertThat(DraftOutcomes.outcomeOf(null, new BadRequestException("역할"))).isNull();
        assertThat(DraftOutcomes.ALL_OUTCOMES).containsExactly("ok", "no_doc", "needs_review", "search_error", "llm_error");
    }
}
