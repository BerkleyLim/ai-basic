package com.example.assistant.rag;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

/**
 * application.yml 의 rag.* 바인딩 (step06).
 *
 * rag:
 *   embedding: { base-url, api-key, model, dimensions, timeout }
 *   chunk:     { max-chars, overlap }
 */
@ConfigurationProperties(prefix = "rag")
public record RagProperties(Embedding embedding, Chunk chunk) {

    /** 임베딩 서버 (OpenAI 호환 /embeddings: Ollama, vLLM, TEI 등) */
    public record Embedding(String baseUrl, String apiKey, String model, int dimensions, Duration timeout) {
    }

    /** 청킹 기준 (04-rag/chunker.py 기본값 300 / 50) */
    public record Chunk(int maxChars, int overlap) {
    }
}
