package com.example.assistant.rag.embedding;

/**
 * 임베딩 서버에 연결할 수 없음 (서버 다운, 네트워크, 시간 초과) → 503 + stage=embedding.
 * DESIGN 5: 임베딩 장애 = 검색 장애. LLM 장애와 구분되게 단계를 알려 준다.
 */
public class EmbeddingUnavailableException extends RuntimeException {
    public EmbeddingUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
