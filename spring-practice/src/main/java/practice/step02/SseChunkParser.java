package practice.step02;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.Optional;

/**
 * Step02 실습: OpenAI 호환 스트리밍(SSE) 한 줄 해석기
 *
 * 스트리밍으로 LLM 을 부르면 응답이 줄 단위로 흘러온다:
 *   data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
 *   data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
 *   data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}
 *   data: [DONE]
 *
 * 할 일: TODO 를 채워서 SseChunkParserTest 를 전부 초록으로.
 *   ./gradlew test --tests "*step02*"
 * 막히면: ../../../../solutions/step02/SseChunkParser.java,
 *        완성본이 실제로 쓰는 곳: spring-support-assistant/.../ai/local/OpenAiCompatibleLlmClient#stream
 *
 * 주의: Spring Boot 4 는 Jackson 3 → 패키지가 tools.jackson.* (예전 예제의 com.fasterxml.jackson.databind 아님)
 */
public class SseChunkParser {

    private final JsonMapper jsonMapper = JsonMapper.builder().build();

    /** 한 줄 해석 결과. done=true 면 스트림 끝([DONE]). */
    public record Chunk(String content, String finishReason, Long promptTokens, Long completionTokens, boolean done) {
    }

    public Optional<Chunk> parse(String line) {
        // TODO 1: line 이 null 이거나 "data:" 로 시작하지 않으면 Optional.empty() (빈 줄, ": ping", "event: ..." 는 무시)

        // TODO 2: "data:" 뒤를 잘라 trim → data. 비어 있으면 Optional.empty()

        // TODO 3: data 가 "[DONE]" 이면 done=true 인 Chunk (나머지 null)

        // TODO 4: JSON 해석  JsonNode root = jsonMapper.readTree(data);
        //   content      = root.path("choices").path(0).path("delta").path("content")  → 문자열이면 asString(), 아니면 null
        //   finishReason = root.path("choices").path(0).path("finish_reason")         → 문자열이면 asString(), 아니면 null
        //   usage 가 객체면 prompt_tokens / completion_tokens 를 asLong()
        //   힌트: node.isString(), node.isObject(), node.isMissingNode()

        return Optional.empty();
    }
}
