package com.example.assistant.assistant;

public final class AssistantDto {

    private AssistantDto() {
    }

    /** 답변 초안 + 비용 추적용 토큰 수 */
    public record DraftResponse(
            Long ticketId,
            String draft,
            long inputTokens,
            long outputTokens
    ) {
    }
}
