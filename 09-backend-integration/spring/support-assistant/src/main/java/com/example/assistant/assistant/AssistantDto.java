package com.example.assistant.assistant;

import java.util.List;

public final class AssistantDto {

    private AssistantDto() {
    }

    /**
     * 답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수
     * + (step04) 초안에 쓴 주문 사실 + (step07) 검색어·출처·내부 참고 — 상담원이 근거를 확인
     *
     * @param model        문서를 못 찾아 LLM 을 부르지 않았으면 null (토큰 0)
     * @param sources      초안 근거로 LLM 에 넣은 문서 조각의 출처 (백엔드가 검색 결과로 붙임, 공개 문서만)
     * @param internalRefs 상담원(admin) 전용 내부 참고 "제목 > 섹션". LLM 에는 넣지 않았다. agent 요청이면 빈 목록
     */
    public record DraftResponse(
            Long ticketId,
            String draft,
            String model,
            long inputTokens,
            long outputTokens,
            List<String> orderFacts,
            String searchQuery,
            List<Source> sources,
            List<String> internalRefs
    ) {
    }

    /** 출처 한 줄. 문서 id 는 재등록하면 바뀌므로 넣지 않는다 (sourceUri 로 찾는다) */
    public record Source(String title, String section, String sourceUri) {
    }
}
