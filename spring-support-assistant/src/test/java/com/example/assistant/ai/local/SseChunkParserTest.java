package com.example.assistant.ai.local;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import static org.assertj.core.api.Assertions.assertThat;

/** step02: 스트리밍 한 줄 해석. 네트워크·LLM 없이 문자열만으로 검증한다. */
class SseChunkParserTest {

    private final SseChunkParser parser = new SseChunkParser(JsonMapper.builder().build());

    @Test
    void 글자_조각을_꺼낸다() {
        var chunk = parser.parse("data: {\"choices\":[{\"delta\":{\"content\":\"안녕\"},\"finish_reason\":null}]}").orElseThrow();
        assertThat(chunk.content()).isEqualTo("안녕");
        assertThat(chunk.finishReason()).isNull();
        assertThat(chunk.done()).isFalse();
    }

    @Test
    void 종료_사유와_토큰_수를_꺼낸다() {
        assertThat(parser.parse("data: {\"choices\":[{\"delta\":{},\"finish_reason\":\"stop\"}]}").orElseThrow().finishReason())
                .isEqualTo("stop");
        var usage = parser.parse("data: {\"choices\":[],\"usage\":{\"prompt_tokens\":120,\"completion_tokens\":40}}").orElseThrow();
        assertThat(usage.promptTokens()).isEqualTo(120);
        assertThat(usage.completionTokens()).isEqualTo(40);
        assertThat(usage.content()).isNull();
    }

    @Test
    void DONE_은_끝_표시() {
        assertThat(parser.parse("data: [DONE]").orElseThrow().done()).isTrue();
    }

    @Test
    void 데이터가_아닌_줄은_무시한다() {
        assertThat(parser.parse("")).isEmpty();
        assertThat(parser.parse(": ping")).isEmpty();
        assertThat(parser.parse("event: message")).isEmpty();
        assertThat(parser.parse(null)).isEmpty();
    }
}
