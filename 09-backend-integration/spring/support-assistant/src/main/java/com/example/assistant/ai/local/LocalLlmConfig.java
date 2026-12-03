package com.example.assistant.ai.local;

import com.example.assistant.ai.AiProperties;
import com.example.assistant.ai.LlmClient;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** ai.provider=local (기본값) 일 때만 등록 */
@Configuration
@ConditionalOnProperty(name = "ai.provider", havingValue = "local", matchIfMissing = true)
public class LocalLlmConfig {

    @Bean
    public LlmClient localLlmClient(AiProperties props) {
        return new OpenAiCompatibleLlmClient(props.local());
    }
}
