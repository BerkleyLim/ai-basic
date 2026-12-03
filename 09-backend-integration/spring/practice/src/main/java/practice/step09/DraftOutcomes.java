package practice.step09;

import java.util.List;

/**
 * Step09 실습: 초안 요청 결과 → 지표 라벨 llm_requests_total{outcome}
 *
 * 배경: 07 의 알림 규칙(alerts.yml)은 "5분 동안 search_error 가 늘었나" 를 본다. 그러려면
 *   1) 결과를 <b>정해진 라벨 몇 개</b>로 나눠야 하고 (라벨 값이 제멋대로면 알림·대시보드가 못 쓴다)
 *   2) 앱이 뜨자마자 모든 라벨을 0 으로 만들어 둬야 한다 (07 카오스 훈련 사고: 처음 생긴 라벨은 increase() 가 0 → 첫 장애에 알림이 안 울림)
 *   3) 사용자 오류(없는 문의 404, 잘못된 요청 400)는 세지 않는다 — 서비스 장애가 아니다
 * 원본: 08-integration/service/support_service.py 의 REQUESTS.labels(...).
 * 완성본: spring/support-assistant/.../ops/DraftOutcomes.java (+ AssistantMetrics 가 ALL_OUTCOMES 로 0 초기화)
 *
 * 할 일: TODO 를 채워서 DraftOutcomesTest 를 전부 초록으로.   ./gradlew test --tests "*step09*"
 * 막히면: solutions/step09/DraftOutcomes.java
 */
public final class DraftOutcomes {


    public record DraftResult(String model, boolean needsReview) {
    }

    public static class SearchUnavailableException extends RuntimeException {
        public SearchUnavailableException(String m) { super(m); }
    }

    public static class LlmUnavailableException extends RuntimeException {
        public LlmUnavailableException(String m) { super(m); }
    }

    public static class LlmServerException extends RuntimeException {
        public LlmServerException(String m) { super(m); }
    }

    public static class AiResponseException extends RuntimeException {
        public AiResponseException(String m) { super(m); }
    }

    public static class NotFoundException extends RuntimeException {
        public NotFoundException(String m) { super(m); }
    }

    public static class BadRequestException extends RuntimeException {
        public BadRequestException(String m) { super(m); }
    }

    /**
     * 기동 시 0 으로 만들 라벨 전체, 이 순서로:
     *   ok · no_doc(관련 문서 없음 → LLM 안 부름) · needs_review(출력 위반·인젝션 의심) · search_error · llm_error
     * (08 의 mcp_error 는 넣지 않는다: 이 앱은 주문을 MCP 가 아니라 Service 로 직접 조회한다)
     */
    public static final List<String> ALL_OUTCOMES = List.of();   // TODO

    private DraftOutcomes() {
    }

    /**
     * @param result 성공했으면 결과 (error 는 null). model 이 "" 또는 null 이면 LLM 을 부르지 않은 응답
     * @param error  실패했으면 예외 (result 는 null)
     * @return 라벨. 세지 않을 요청이면 null
     *   - SearchUnavailableException → search_error
     *   - LlmUnavailableException · LlmServerException · AiResponseException(거절·잘림) → llm_error
     *   - 그 밖의 예외 (NotFound 404, BadRequest 400, 모르는 것) → null
     *   - 성공: LLM 안 부름 → no_doc (needsReview 여도) / needsReview → needs_review / 나머지 → ok
     */
    public static String outcomeOf(DraftResult result, Throwable error) {
        // TODO
        throw new UnsupportedOperationException("TODO");
    }

    /** /metrics 에 기동 직후 나와야 하는 줄. 예: llm_requests_total{outcome="ok"} 0.0  (ALL_OUTCOMES 순서) */
    public static List<String> zeroLines() {
        // TODO
        throw new UnsupportedOperationException("TODO");
    }
}
