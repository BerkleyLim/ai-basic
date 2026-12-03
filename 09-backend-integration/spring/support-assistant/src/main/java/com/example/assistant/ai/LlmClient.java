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

    /**
     * 스트리밍 생성 (step02). 글자 조각이 생길 때마다 onToken 을 부르고, 끝나면 전체 결과를 돌려준다.
     *
     * 기본 구현은 "한 번에 생성해서 한 조각으로 전달" — 스트리밍을 지원하지 않는 구현체(Claude 비교용 등)도
     * 같은 인터페이스로 쓸 수 있게 한다. 자체 LLM 구현체는 진짜 스트리밍으로 덮어쓴다.
     */
    default LlmResult stream(LlmRequest request, java.util.function.Consumer<String> onToken) {
        LlmResult result = generate(request);
        onToken.accept(result.text());
        return result;
    }

    /**
     * 요청: system 프롬프트 + 사용자 메시지 (+ 선택: 응답 JSON 스키마, step03).
     * jsonSchema 가 있으면 자체 LLM 구현체는 response_format=json_schema 로 보내 **스키마에 맞는 JSON 만** 나오게 한다
     * (Ollama / vLLM 의 구조화 출력). 없으면 일반 텍스트.
     */
    record LlmRequest(String system, String userMessage, java.util.Map<String, Object> jsonSchema) {
        public LlmRequest(String system, String userMessage) {
            this(system, userMessage, null);
        }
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
