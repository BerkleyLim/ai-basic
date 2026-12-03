package com.example.assistant.assistant;

public final class AssistantDto {

    private AssistantDto() {
    }

    /** 답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수 */
    public record DraftResponse(
            Long ticketId,
            String draft,
            String model,
            long inputTokens,
            long outputTokens
    ) {
    }
}
