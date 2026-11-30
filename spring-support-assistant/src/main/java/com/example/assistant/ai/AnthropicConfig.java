package com.example.assistant.ai;

import com.anthropic.client.AnthropicClient;
import com.anthropic.client.okhttp.AnthropicOkHttpClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * step01: LLM 클라이언트를 Bean 으로 등록.
 * Python 쪽 01-llm-api/common.py 와 같은 역할.
 */
@Configuration
@EnableConfigurationProperties(AiProperties.class)
public class AnthropicConfig {

    @Bean
    public AnthropicClient anthropicClient(AiProperties props) {
        // API 키는 코드/yml 에 직접 쓰지 않는다. .env 또는 환경변수 → ai.anthropic.api-key
        if (props.apiKey() != null && !props.apiKey().isBlank()) {
            return AnthropicOkHttpClient.builder().apiKey(props.apiKey()).build();
        }
        // 키가 없으면 환경변수 기반으로 생성 (호출 시점에 인증 에러)
        return AnthropicOkHttpClient.fromEnv();
    }
}
