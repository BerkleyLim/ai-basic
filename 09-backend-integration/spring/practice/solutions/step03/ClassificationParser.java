package practice.step03;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.Locale;

/**
 * [정답] Step03 실습: LLM 이 돌려준 분류 JSON 을 검증된 결과로 바꾸기
 *
 * 작은 자체 LLM 은 JSON 스키마를 줘도 이런 걸 섞어 보낸다 (그래서 백엔드가 다시 검증한다):
 *   ```json ... ```  코드 블록 / "refund" 소문자 / "배송 문의" 한국어 / 목록에 없는 값 / reason 누락 / JSON 아님
 *
 * 할 일: TODO 를 채워서 ClassificationParserTest 를 전부 초록으로.
 *   ./gradlew test --tests "*step03*"
 * 막히면: solutions/step03/ClassificationParser.java,
 *        완성본: spring/support-assistant/.../assistant/classify/ClassificationParser.java
 */
public class ClassificationParser {

    public enum Category { REFUND, DELIVERY, ACCOUNT, ORDER, PAYMENT, OTHER }

    public enum Urgency { HIGH, NORMAL, LOW }

    public record Result(Category category, Urgency urgency, String reason) {
    }

    /** 검증 실패 → 완성본에서는 422 (AiResponseException) */
    public static class InvalidResultException extends RuntimeException {
        public InvalidResultException(String message) {
            super(message);
        }
    }

    private final JsonMapper jsonMapper = JsonMapper.builder().build();

    public Result parse(String llmText) {
        if (llmText == null || llmText.isBlank()) {
            throw new InvalidResultException("분류 결과가 비어 있습니다.");
        }
        JsonNode root;
        try {
            root = jsonMapper.readTree(stripCodeFence(llmText));
        } catch (JacksonException e) {
            throw new InvalidResultException("분류 결과가 JSON 이 아닙니다.");
        }
        String reason = text(root, "reason");
        if (reason == null || reason.isBlank()) {
            throw new InvalidResultException("분류 근거(reason)가 없습니다.");
        }
        return new Result(category(text(root, "category")), urgency(text(root, "urgency")), reason.strip());
    }

    /** ```json\n{...}\n``` → {...}. 코드 블록이 아니면 그대로(strip). */
    static String stripCodeFence(String text) {
        String t = text.strip();
        if (t.startsWith("```")) {
            int firstNewline = t.indexOf('\n');
            int lastFence = t.lastIndexOf("```");
            if (firstNewline > 0 && lastFence > firstNewline) {
                return t.substring(firstNewline + 1, lastFence).strip();
            }
        }
        return t;
    }

    /** 대소문자 무시하고 enum 이름으로. 안 되면 한국어 키워드(환불·반품→REFUND, 배송→DELIVERY, 계정·로그인→ACCOUNT,
     *  주문→ORDER, 결제→PAYMENT). 그래도 아니면 OTHER. null 도 OTHER. */
    static Category category(String value) {
        if (value == null) return Category.OTHER;
        String v = value.strip();
        try {
            return Category.valueOf(v.toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException e) {
            if (v.contains("환불") || v.contains("반품")) return Category.REFUND;
            if (v.contains("배송")) return Category.DELIVERY;
            if (v.contains("계정") || v.contains("로그인")) return Category.ACCOUNT;
            if (v.contains("주문")) return Category.ORDER;
            if (v.contains("결제")) return Category.PAYMENT;
            return Category.OTHER;
        }
    }

    /** HIGH/높음/긴급 → HIGH, LOW/낮음 → LOW, 그 외·null → NORMAL */
    static Urgency urgency(String value) {
        if (value == null) return Urgency.NORMAL;
        return switch (value.strip().toUpperCase(Locale.ROOT)) {
            case "HIGH", "높음", "긴급" -> Urgency.HIGH;
            case "LOW", "낮음" -> Urgency.LOW;
            default -> Urgency.NORMAL;
        };
    }

    private static String text(JsonNode root, String field) {
        JsonNode node = root.path(field);
        return node.isString() ? node.asString() : null;
    }
}
