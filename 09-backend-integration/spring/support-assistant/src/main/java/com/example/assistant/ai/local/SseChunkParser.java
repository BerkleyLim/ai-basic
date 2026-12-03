package com.example.assistant.ai.local;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.Optional;

/**
 * OpenAI 호환 스트리밍 응답(SSE) 한 줄을 해석한다 (step02).
 *
 * 스트리밍(stream=true)으로 부르면 응답이 한 번에 오지 않고 줄 단위로 흘러온다:
 * <pre>
 * data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
 * data: {"choices":[{"delta":{"content":"하세요"},"finish_reason":null}]}
 * data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
 * data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}   ← stream_options.include_usage
 * data: [DONE]
 * </pre>
 * 빈 줄, "data:" 가 아닌 줄(주석 ": ping" 등)은 무시한다.
 *
 * 네트워크 없이 문자열만 다루는 순수 함수라 단위 테스트하기 쉽다 (spring-practice step02 의 실습 대상).
 * Spring Boot 4 는 Jackson 3 (패키지 tools.jackson.*) 를 쓴다. 예전 예제의 com.fasterxml.jackson.databind 가 아니다.
 */
public class SseChunkParser {

    private final JsonMapper jsonMapper;

    public SseChunkParser(JsonMapper jsonMapper) {
        this.jsonMapper = jsonMapper;
    }

    /** 한 줄 해석 결과. done=true 면 스트림 끝([DONE]). */
    public record Chunk(String content, String finishReason, Long promptTokens, Long completionTokens, boolean done) {
        static Chunk doneMarker() {
            return new Chunk(null, null, null, null, true);
        }
    }

    public Optional<Chunk> parse(String line) {
        if (line == null || !line.startsWith("data:")) {
            return Optional.empty();                       // 빈 줄, 주석, event: 줄 등
        }
        String data = line.substring("data:".length()).trim();
        if (data.isEmpty()) {
            return Optional.empty();
        }
        if ("[DONE]".equals(data)) {
            return Optional.of(Chunk.doneMarker());
        }

        JsonNode root = jsonMapper.readTree(data);
        String content = null;
        String finishReason = null;
        JsonNode choice = root.path("choices").path(0);
        if (!choice.isMissingNode()) {
            JsonNode c = choice.path("delta").path("content");
            content = c.isString() ? c.asString() : null;
            JsonNode f = choice.path("finish_reason");
            finishReason = f.isString() ? f.asString() : null;
        }
        Long prompt = null;
        Long completion = null;
        JsonNode usage = root.path("usage");
        if (usage.isObject()) {
            prompt = usage.path("prompt_tokens").asLong();
            completion = usage.path("completion_tokens").asLong();
        }
        return Optional.of(new Chunk(content, finishReason, prompt, completion, false));
    }
}
