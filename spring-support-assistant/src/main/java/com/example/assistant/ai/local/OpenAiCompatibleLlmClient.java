package com.example.assistant.ai.local;

import com.example.assistant.ai.AiProperties;
import com.example.assistant.ai.LlmClient;
import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;

/**
 * 자체 LLM 클라이언트 (step01b).
 *
 * Ollama, vLLM 은 둘 다 "OpenAI 호환 API" (POST {base-url}/chat/completions) 를 제공한다.
 * → 이 클래스 하나로 개발(Ollama) / 운영(vLLM) 모두 사용. base-url 만 바꾼다.
 *
 * SDK 없이 Spring RestClient 로 직접 호출한다. 사내 다른 API 를 부르는 것과 똑같다.
 */
@Slf4j
public class OpenAiCompatibleLlmClient implements LlmClient {

    private final RestClient restClient;
    private final AiProperties.Local props;

    public OpenAiCompatibleLlmClient(AiProperties.Local props) {
        this.props = props;

        // LLM 은 느리다 → 일반 API 와 타임아웃을 분리한다.
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))      // 서버가 죽었으면 빨리 실패
                .build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(props.timeout());          // 생성은 오래 걸릴 수 있음

        RestClient.Builder builder = RestClient.builder()
                .baseUrl(props.baseUrl())
                .requestFactory(factory);
        if (props.apiKey() != null && !props.apiKey().isBlank()) {
            // vLLM 을 --api-key 로 띄운 경우 (Ollama 는 키 없음)
            builder.defaultHeader("Authorization", "Bearer " + props.apiKey());
        }
        this.restClient = builder.build();
    }

    @Override
    public LlmResult generate(LlmRequest request) {
        ChatRequest body = new ChatRequest(
                props.model(),
                List.of(new Message("system", request.system()),
                        new Message("user", request.userMessage())),
                props.maxTokens(),
                false
        );

        long started = System.currentTimeMillis();
        ChatResponse response;
        try {
            response = restClient.post()
                    .uri("/chat/completions")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body)
                    .retrieve()
                    .body(ChatResponse.class);
        } catch (ResourceAccessException e) {
            // 연결 거부, 타임아웃 → 서버가 죽었거나 너무 느림
            throw new LlmUnavailableException("LLM 서버 연결 실패: " + props.baseUrl(), e);
        } catch (RestClientResponseException e) {
            // 4xx/5xx → 예: 모델 이름 틀림(404), 서버 오류(500)
            throw new LlmServerException(e.getStatusCode().value(), e.getResponseBodyAsString(), e);
        }

        if (response == null || response.choices() == null || response.choices().isEmpty()) {
            throw new LlmServerException(502, "LLM 응답이 비어 있습니다.", null);
        }

        Choice choice = response.choices().getFirst();
        long inputTokens = response.usage() != null ? response.usage().promptTokens() : 0;
        long outputTokens = response.usage() != null ? response.usage().completionTokens() : 0;

        // 운영 관점: 요청마다 모델, 토큰, 지연시간을 남긴다 (07 LLMOps 에서 지표로 발전)
        log.info("llm provider=local model={} in={} out={} finish={} elapsedMs={}",
                response.model(), inputTokens, outputTokens, choice.finishReason(),
                System.currentTimeMillis() - started);

        return new LlmResult(
                choice.message() != null ? choice.message().content() : "",
                toFinishReason(choice.finishReason()),
                response.model(),
                inputTokens,
                outputTokens
        );
    }

    private static FinishReason toFinishReason(String finishReason) {
        if (finishReason == null) return FinishReason.OTHER;
        return switch (finishReason) {
            case "stop" -> FinishReason.STOP;
            case "length" -> FinishReason.LENGTH;
            case "content_filter" -> FinishReason.REFUSAL;
            default -> FinishReason.OTHER;
        };
    }

    // ---- OpenAI 호환 API 요청/응답 JSON (필요한 필드만) ----

    record ChatRequest(
            String model,
            List<Message> messages,
            @JsonProperty("max_tokens") long maxTokens,
            boolean stream
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record Message(String role, String content) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record ChatResponse(String model, List<Choice> choices, Usage usage) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record Choice(Message message, @JsonProperty("finish_reason") String finishReason) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record Usage(@JsonProperty("prompt_tokens") long promptTokens,
                 @JsonProperty("completion_tokens") long completionTokens) {
    }
}
