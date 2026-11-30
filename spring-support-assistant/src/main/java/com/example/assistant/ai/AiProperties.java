package com.example.assistant.ai;

import org.springframework.boot.context.properties.ConfigurationProperties;

/** application.yml 의 ai.anthropic.* 바인딩 */
@ConfigurationProperties(prefix = "ai.anthropic")
public record AiProperties(String apiKey, String model, long maxTokens) {
}
