package com.example.assistant.assistant;

import com.example.assistant.assistant.guardrail.Violation;

import java.util.List;

public final class AssistantDto {

    private AssistantDto() {
    }

    /**
     * 답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수
     * + (step04) 초안에 쓴 주문 사실 + (step07) 검색어·출처·내부 참고 — 상담원이 근거를 확인
     * + (step08) 가드레일 결과 — 상담원이 검토해야 하는지
     *
     * @param model              LLM 을 부르지 않았으면(문서 없음·관련성 문턱 미만) 빈 문자열 "" (토큰 0). Node/Python 과 같게
     * @param sources            초안 근거로 LLM 에 넣은 문서 조각의 출처 (백엔드가 검색 결과로 붙임, 공개 문서만)
     * @param internalRefs       상담원(admin) 전용 내부 참고 "제목 > 섹션". LLM 에는 넣지 않았다. agent 요청이면 빈 목록
     * @param needsReview        출력 위반이 있거나 인젝션 의심이면 true → 그대로 보내지 말고 상담원이 검토 (초안은 막지 않는다)
     * @param violations         출력 가드레일 위반 [{rule, evidence}]
     * @param piiMasked          LLM 에 보내기 전에 가린 개인정보 종류 (예 ["전화번호"])
     * @param injectionSuspected 문의에 지시 탈취 문구가 있음 (차단하지 않고 표시만)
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
            List<String> internalRefs,
            boolean needsReview,
            List<Violation> violations,
            List<String> piiMasked,
            boolean injectionSuspected
    ) {
    }

    /** 출처 한 줄. 문서 id 는 재등록하면 바뀌므로 넣지 않는다 (sourceUri 로 찾는다) */
    public record Source(String title, String section, String sourceUri) {
    }
}
