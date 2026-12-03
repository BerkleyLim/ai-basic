package com.example.assistant.ai.anthropic;

import com.anthropic.client.AnthropicClient;
import com.anthropic.client.okhttp.AnthropicOkHttpClient;
import com.example.assistant.ai.AiProperties;
import com.example.assistant.ai.LlmClient;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** ai.provider=anthropic 일 때만 등록 (비교용) */
@Configuration
@ConditionalOnProperty(name = "ai.provider", havingValue = "anthropic")
public class AnthropicLlmConfig {

    @Bean
    public AnthropicClient anthropicClient(AiProperties props) {
        String apiKey = props.anthropic().apiKey();
        if (apiKey != null && !apiKey.isBlank()) {
            return AnthropicOkHttpClient.builder().apiKey(apiKey).build();
        }
        return AnthropicOkHttpClient.fromEnv();   // 키 없으면 호출 시점에 인증 에러
    }

    @Bean
    public LlmClient anthropicLlmClient(AnthropicClient client, AiProperties props) {
        return new AnthropicLlmClient(client, props.anthropic());
    }
}
