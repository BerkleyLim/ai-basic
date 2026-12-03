package practice.step02;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

/** Step02 실습 채점 — 이 테스트가 전부 초록이면 성공. 테스트는 고치지 말 것. */
class SseChunkParserTest {

    private final SseChunkParser parser = new SseChunkParser();

    @Test
    void 글자_조각을_꺼낸다() {
        var chunk = parser.parse("data: {\"choices\":[{\"delta\":{\"content\":\"안녕\"},\"finish_reason\":null}]}").orElseThrow();
        assertThat(chunk.content()).isEqualTo("안녕");
        assertThat(chunk.finishReason()).isNull();
        assertThat(chunk.done()).isFalse();
    }

    @Test
    void 종료_사유를_꺼낸다() {
        var chunk = parser.parse("data: {\"choices\":[{\"delta\":{},\"finish_reason\":\"length\"}]}").orElseThrow();
        assertThat(chunk.finishReason()).isEqualTo("length");   // 잘림 → 서비스는 422 로 처리 (step01)
        assertThat(chunk.content()).isNull();
    }

    @Test
    void 마지막_usage_줄에서_토큰_수를_꺼낸다() {
        var chunk = parser.parse("data: {\"choices\":[],\"usage\":{\"prompt_tokens\":173,\"completion_tokens\":347}}").orElseThrow();
        assertThat(chunk.promptTokens()).isEqualTo(173);
        assertThat(chunk.completionTokens()).isEqualTo(347);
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
        assertThat(parser.parse("data:   ")).isEmpty();
        assertThat(parser.parse(null)).isEmpty();
    }

    @Test
    void 조각들을_이어_붙이면_전체_문장() {
        String[] lines = {
                "data: {\"choices\":[{\"delta\":{\"content\":\"환불은 \"}}]}",
                "",
                "data: {\"choices\":[{\"delta\":{\"content\":\"7일 이내\"}}]}",
                "data: {\"choices\":[{\"delta\":{\"content\":\"입니다.\"},\"finish_reason\":\"stop\"}]}",
                "data: [DONE]",
        };
        StringBuilder text = new StringBuilder();
        for (String line : lines) {
            parser.parse(line).map(SseChunkParser.Chunk::content).ifPresent(c -> { if (c != null) text.append(c); });
        }
        assertThat(text).hasToString("환불은 7일 이내입니다.");
    }
}
