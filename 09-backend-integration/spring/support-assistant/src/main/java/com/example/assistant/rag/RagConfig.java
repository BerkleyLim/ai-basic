package com.example.assistant.rag;

import com.example.assistant.rag.embedding.EmbeddingClient;
import com.example.assistant.rag.embedding.OpenAiCompatibleEmbeddingClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** step06: 임베딩 클라이언트 등록. LlmClient 처럼 인터페이스 뒤에 숨긴다 (구현 교체 = 이 Bean 만 바꾸기). */
@Configuration
@EnableConfigurationProperties(RagProperties.class)
public class RagConfig {

    @Bean
    public EmbeddingClient embeddingClient(RagProperties props) {
        return new OpenAiCompatibleEmbeddingClient(props.embedding());
    }
}
