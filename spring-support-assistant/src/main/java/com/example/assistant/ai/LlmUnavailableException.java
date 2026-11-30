package com.example.assistant.ai;

/**
 * LLM 서버에 연결할 수 없음 (자체 LLM 서버 다운, 네트워크, 타임아웃).
 * 운영에서 가장 흔한 장애 → 503 으로 응답하고 알림 대상.
 */
public class LlmUnavailableException extends RuntimeException {
    public LlmUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
