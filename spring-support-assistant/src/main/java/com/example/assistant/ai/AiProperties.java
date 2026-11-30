package com.example.assistant.ai;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

/**
 * application.yml 의 ai.* 바인딩.
 *
 * ai:
 *   provider: local          # local | anthropic
 *   local:     { base-url, api-key, model, max-tokens, timeout }
 *   anthropic: { api-key, model, max-tokens }
 */
@ConfigurationProperties(prefix = "ai")
public record AiProperties(String provider, Local local, Anthropic anthropic) {

    /** 자체 LLM (OpenAI 호환 API: Ollama, vLLM) */
    public record Local(String baseUrl, String apiKey, String model, long maxTokens, Duration timeout) {
    }

    /** Claude API (비교용) */
    public record Anthropic(String apiKey, String model, long maxTokens) {
    }
}
