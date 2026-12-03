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
import tools.jackson.databind.json.JsonMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.stream.Stream;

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
    private final HttpClient httpClient;          // 스트리밍은 JDK HttpClient 로 줄 단위로 읽는다 (step02)
    private final JsonMapper jsonMapper = JsonMapper.builder().build();
    private final SseChunkParser parser = new SseChunkParser(jsonMapper);

    public OpenAiCompatibleLlmClient(AiProperties.Local props) {
        this.props = props;

        // LLM 은 느리다 → 일반 API 와 타임아웃을 분리한다.
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))      // 서버가 죽었으면 빨리 실패
                .build();
        this.httpClient = httpClient;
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
                false,
                responseFormat(request)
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
            // 연결 거부(서버 다운) vs 생성 시간 초과(서버는 살아 있는데 느림) — 운영자가 볼 곳이 다르다
            throw new LlmUnavailableException(unavailableMessage(e), e);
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

    /**
     * 진짜 스트리밍 (step02). stream=true 로 요청하고 "data: {...}" 줄을 하나씩 읽어 onToken 으로 넘긴다.
     *
     * RestClient 는 응답을 다 받은 뒤 변환하는 방식이라, 줄 단위로 읽으려고 JDK HttpClient 의 ofLines() 를 쓴다.
     * TTFT(첫 글자까지 시간)를 로그로 남긴다 — 사용자가 "느리다" 고 느끼는 지점 (07 LLMOps 의 핵심 지표).
     */
    @Override
    public LlmResult stream(LlmRequest request, Consumer<String> onToken) {
        Map<String, Object> body = Map.of(
                "model", props.model(),
                "messages", List.of(Map.of("role", "system", "content", request.system()),
                                    Map.of("role", "user", "content", request.userMessage())),
                "max_tokens", props.maxTokens(),
                "stream", true,
                "stream_options", Map.of("include_usage", true));

        HttpRequest.Builder http = HttpRequest.newBuilder(URI.create(props.baseUrl() + "/chat/completions"))
                .timeout(props.timeout())
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(jsonMapper.writeValueAsString(body)));
        if (props.apiKey() != null && !props.apiKey().isBlank()) {
            http.header("Authorization", "Bearer " + props.apiKey());
        }

        long started = System.currentTimeMillis();
        HttpResponse<Stream<String>> response;
        try {
            response = httpClient.send(http.build(), HttpResponse.BodyHandlers.ofLines());
        } catch (IOException e) {
            throw new LlmUnavailableException(unavailableMessage(e), e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new LlmUnavailableException("LLM 호출이 중단되었습니다.", e);
        }
        if (response.statusCode() >= 400) {
            String error = String.join("\n", response.body().toList());
            throw new LlmServerException(response.statusCode(), error, null);
        }

        StringBuilder text = new StringBuilder();
        String[] finish = {null};
        long[] tokens = {0, 0};
        long[] firstTokenAt = {-1};
        try (Stream<String> lines = response.body()) {
            lines.map(parser::parse).flatMap(java.util.Optional::stream).forEach(chunk -> {
                if (chunk.content() != null && !chunk.content().isEmpty()) {
                    if (firstTokenAt[0] < 0) firstTokenAt[0] = System.currentTimeMillis();
                    text.append(chunk.content());
                    onToken.accept(chunk.content());
                }
                if (chunk.finishReason() != null) finish[0] = chunk.finishReason();
                if (chunk.promptTokens() != null) tokens[0] = chunk.promptTokens();
                if (chunk.completionTokens() != null) tokens[1] = chunk.completionTokens();
            });
        }

        long ttft = firstTokenAt[0] < 0 ? -1 : firstTokenAt[0] - started;
        log.info("llm provider=local stream=true model={} in={} out={} finish={} ttftMs={} elapsedMs={}",
                props.model(), tokens[0], tokens[1], finish[0], ttft, System.currentTimeMillis() - started);
        return new LlmResult(text.toString(), toFinishReason(finish[0]), props.model(), tokens[0], tokens[1]);
    }

    /**
     * 장애 원인을 로그에서 바로 구분되게 (step04 실측에서 발견: 생성 타임아웃이 "연결 실패" 로 찍혀서
     * 운영자가 서버 다운으로 오해할 수 있었다. 실제로는 Ollama 가 살아 있고 부하로 느렸다).
     *   - 시간 초과 → 서버 부하·대기열·긴 프롬프트 확인 (07 runbook 03-slow)
     *   - 연결 실패 → 서버 프로세스·네트워크 확인 (07 runbook 02-llm-down)
     */
    private String unavailableMessage(Exception e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof java.net.http.HttpTimeoutException) {
                return "LLM 응답 시간 초과 (timeout=%ss, 서버는 살아 있음 → 부하·대기열 확인): %s"
                        .formatted(props.timeout().toSeconds(), props.baseUrl());
            }
        }
        return "LLM 서버 연결 실패 (서버 다운·네트워크 확인): " + props.baseUrl();
    }

    /**
     * step03: 구조화 출력. 스키마가 있으면 OpenAI 호환 response_format 으로 보낸다.
     * Ollama 는 이 스키마로 **생성 자체를 제한**한다 (문법 기반 디코딩). 그래도 백엔드는 결과를 다시 검증한다.
     */
    private static Map<String, Object> responseFormat(LlmRequest request) {
        if (request.jsonSchema() == null) return null;
        return Map.of("type", "json_schema",
                "json_schema", Map.of("name", "result", "strict", true, "schema", request.jsonSchema()));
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

    @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
    record ChatRequest(
            String model,
            List<Message> messages,
            @JsonProperty("max_tokens") long maxTokens,
            boolean stream,
            @JsonProperty("response_format") Map<String, Object> responseFormat   // step03 (없으면 안 보냄)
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
