package com.example.assistant.ai;

/**
 * LLM 호출 인터페이스 (step01b).
 *
 * AssistantService 는 이 인터페이스만 안다. 실제 구현은 설정(ai.provider)으로 고른다.
 *   - local     : 자체 LLM (Ollama / vLLM 의 OpenAI 호환 API) ← 기본값
 *   - anthropic : Claude API (비교용)
 *
 * Java 로 치면 JDBC 인터페이스. 드라이버(구현체)만 바꾸면 DB 를 바꿀 수 있는 것처럼,
 * 구현체만 바꾸면 외부 API ↔ 사내 LLM 을 바꿀 수 있다.
 */
public interface LlmClient {

    LlmResult generate(LlmRequest request);

    /** 요청: system 프롬프트 + 사용자 메시지 (멀티턴은 이후 step 에서 확장) */
    record LlmRequest(String system, String userMessage) {
    }

    /** 응답: 제공자와 무관한 공통 형태 */
    record LlmResult(
            String text,
            FinishReason finishReason,
            String model,
            long inputTokens,
            long outputTokens
    ) {
    }

    /**
     * 왜 끝났나. 제공자마다 이름이 달라서 공통으로 맞춘다.
     *   Anthropic stop_reason : end_turn / max_tokens / refusal
     *   OpenAI 호환 finish_reason : stop / length / content_filter
     */
    enum FinishReason {
        STOP,       // 정상 종료
        LENGTH,     // 길이 제한으로 잘림
        REFUSAL,    // 거절 / 콘텐츠 필터
        OTHER
    }
}
