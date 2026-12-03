package practice.step03;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.Locale;

/**
 * Step03 실습: LLM 이 돌려준 분류 JSON 을 검증된 결과로 바꾸기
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
        // TODO 1: null 이거나 공백뿐이면 InvalidResultException

        // TODO 2: stripCodeFence 로 코드 블록 벗기고 jsonMapper.readTree(...)
        //         JacksonException 이 나면 InvalidResultException("JSON 아님")

        // TODO 3: reason 이 없거나 공백이면 InvalidResultException

        // TODO 4: new Result(category(...), urgency(...), reason.strip())
        throw new UnsupportedOperationException("TODO");
    }

    /** ```json\n{...}\n``` → {...}. 코드 블록이 아니면 그대로(strip). */
    static String stripCodeFence(String text) {
        // TODO 5: "```" 로 시작하면 첫 줄바꿈 다음부터 마지막 "```" 앞까지
        return text.strip();
    }

    /** 대소문자 무시하고 enum 이름으로. 안 되면 한국어 키워드(환불·반품→REFUND, 배송→DELIVERY, 계정·로그인→ACCOUNT,
     *  주문→ORDER, 결제→PAYMENT). 그래도 아니면 OTHER. null 도 OTHER. */
    static Category category(String value) {
        // TODO 6
        return Category.OTHER;
    }

    /** HIGH/높음/긴급 → HIGH, LOW/낮음 → LOW, 그 외·null → NORMAL */
    static Urgency urgency(String value) {
        // TODO 7
        return Urgency.NORMAL;
    }

    private static String text(JsonNode root, String field) {
        JsonNode node = root.path(field);
        return node.isString() ? node.asString() : null;
    }
}
