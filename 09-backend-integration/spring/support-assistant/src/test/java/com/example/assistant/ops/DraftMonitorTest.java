package com.example.assistant.ops;

import com.example.assistant.ai.LlmClient.FinishReason;
import com.example.assistant.ai.LlmClient.LlmResult;
import com.example.assistant.assistant.AssistantDto;
import com.example.assistant.assistant.guardrail.Violation;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import com.example.assistant.rag.search.SearchUnavailableException;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step09: 구조화 로그 한 줄 — 필요한 필드는 있고, 본문·PII·evidence 는 없다 */
class DraftMonitorTest {

    private static final String PHONE = "010-1234-5678";
    private static final String DRAFT_BODY = "고객님 " + PHONE + " 로 연락드리겠습니다. [회사명]";

    @Test
    void 성공_로그는_필드만_있고_본문과_PII_는_없다() {
        DraftTrace trace = new DraftTrace(7L, true);
        trace.next("search");
        trace.next("llm");
        trace.firstToken();
        trace.llmResult(new LlmResult(DRAFT_BODY, FinishReason.STOP, "qwen2.5:7b", 900, 120));
        trace.end();
        AssistantDto.DraftResponse res = new AssistantDto.DraftResponse(7L, DRAFT_BODY, "qwen2.5:7b", 900, 120, List.of(),
                "제 번호 [전화번호] 환불", List.of(), List.of(), true,
                List.of(new Violation("invented_contact", PHONE), new Violation("placeholder", "[회사명]")),
                List.of("전화번호"), false);

        String line = DraftMonitor.logLine(trace, res, null, "needs_review");

        JsonNode j = JsonMapper.builder().build().readTree(line);
        assertThat(j.path("ticket").asLong()).isEqualTo(7);
        assertThat(j.path("outcome").asString()).isEqualTo("needs_review");
        assertThat(j.path("model").asString()).isEqualTo("qwen2.5:7b");
        assertThat(j.path("inputTokens").asLong()).isEqualTo(900);
        assertThat(j.path("outputTokens").asLong()).isEqualTo(120);
        assertThat(j.path("steps").has("order")).isTrue();
        assertThat(j.path("steps").has("search")).isTrue();
        assertThat(j.path("steps").has("llm")).isTrue();
        assertThat(j.path("steps").has("total")).isTrue();
        assertThat(j.path("ttft").isNumber()).isTrue();
        assertThat(j.path("needsReview").asBoolean()).isTrue();
        assertThat(j.path("violations").toString()).isEqualTo("[\"invented_contact\",\"placeholder\"]");
        assertThat(line).doesNotContain(PHONE).doesNotContain("고객님").doesNotContain("[회사명]")
                .doesNotContain("[전화번호]").doesNotContain("환불");   // 초안·evidence·검색어(문의 본문) 없음
        assertThat(line).doesNotContain("\n");   // 한 줄
    }

    @Test
    void 장애_로그는_stage_와_원인_클래스명() {
        DraftTrace trace = new DraftTrace(3L, false);
        trace.next("search");
        SearchUnavailableException e = new SearchUnavailableException("문서 검색 실패 (질문 임베딩): http://10.0.0.5:11434 연결 거부",
                new EmbeddingUnavailableException("임베딩 서버 연결 실패", null));

        String line = DraftMonitor.logLine(trace, null, e, "search_error");

        JsonNode j = JsonMapper.builder().build().readTree(line);
        assertThat(j.path("outcome").asString()).isEqualTo("search_error");
        assertThat(j.path("stage").asString()).isEqualTo("search");
        assertThat(j.path("error").asString()).isEqualTo("SearchUnavailableException");
        assertThat(j.path("cause").asString()).isEqualTo("EmbeddingUnavailableException");
        assertThat(j.path("model").asString()).isEmpty();
        assertThat(line).doesNotContain("10.0.0.5");   // 예외 메시지(내부 주소 등)는 넣지 않는다
    }
}
