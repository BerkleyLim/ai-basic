package com.example.assistant.ai;

/**
 * LLM 서버가 에러 응답을 줌 (모델 이름 틀림 404, 서버 내부 오류 500 등) → 502.
 */
public class LlmServerException extends RuntimeException {
    private final int statusCode;

    public LlmServerException(int statusCode, String message, Throwable cause) {
        super(message, cause);
        this.statusCode = statusCode;
    }

    public int statusCode() {
        return statusCode;
    }
}
