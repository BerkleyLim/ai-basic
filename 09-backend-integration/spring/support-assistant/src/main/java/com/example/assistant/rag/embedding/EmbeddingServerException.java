package com.example.assistant.rag.embedding;

/** 임베딩 서버가 에러 응답 (모델 이름 틀림 404, 서버 오류 500) 또는 응답 모양이 이상함 → 502 + stage=embedding */
public class EmbeddingServerException extends RuntimeException {
    private final int statusCode;

    public EmbeddingServerException(int statusCode, String message, Throwable cause) {
        super(message, cause);
        this.statusCode = statusCode;
    }

    public int statusCode() {
        return statusCode;
    }
}
