package practice.step09;

import java.util.List;

/**
 * Step09 정답 — src/main/java/practice/step09/DraftOutcomes.java 에 붙여 넣으면 테스트가 초록.
 * 완성본: spring/support-assistant/.../ops/DraftOutcomes.java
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

    public static final List<String> ALL_OUTCOMES = List.of("ok", "no_doc", "needs_review", "search_error", "llm_error");

    private DraftOutcomes() {
    }

    public static String outcomeOf(DraftResult result, Throwable error) {
        if (error != null) {
            if (error instanceof SearchUnavailableException) return "search_error";
            if (error instanceof LlmUnavailableException || error instanceof LlmServerException
                    || error instanceof AiResponseException) return "llm_error";
            return null;   // 404 · 400 · 모르는 예외는 세지 않는다
        }
        if (result == null) return null;
        if (result.model() == null || result.model().isEmpty()) return "no_doc";   // LLM 을 안 불렀다
        return result.needsReview() ? "needs_review" : "ok";
    }

    public static List<String> zeroLines() {
        return ALL_OUTCOMES.stream().map(o -> "llm_requests_total{outcome=\"" + o + "\"} 0.0").toList();
    }
}
