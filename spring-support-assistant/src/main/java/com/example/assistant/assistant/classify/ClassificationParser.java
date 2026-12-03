package com.example.assistant.assistant.classify;

import com.example.assistant.common.AiResponseException;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.Locale;
import java.util.Map;

/**
 * LLM 이 돌려준 분류 JSON → 검증된 결과 (step03).
 *
 * JSON 스키마로 생성을 제한해도 **백엔드는 다시 검증**한다 (스키마 미지원 서빙 엔진, 모델 교체, Claude 비교 모드 등).
 * 작은 자체 LLM 이 실제로 자주 하는 것들을 받아 준다:
 *   - ```json ... ``` 코드 블록으로 감싸기          → 벗겨서 해석
 *   - "refund", "환불" 처럼 대소문자·한국어로 쓰기    → enum 으로 매핑
 *   - 목록에 없는 카테고리                          → OTHER (분류 실패로 막지 않는다)
 *   - JSON 자체가 깨짐, reason 없음                 → AiResponseException (422)
 *
 * 네트워크·LLM 없이 문자열만 다루는 순수 함수 → 단위 테스트 (spring-practice step03 의 실습 대상).
 */
public class ClassificationParser {

    public record Result(TicketCategory category, Urgency urgency, String reason) {
    }

    private static final Map<String, TicketCategory> KOREAN = Map.of(
            "환불", TicketCategory.REFUND, "반품", TicketCategory.REFUND,
            "배송", TicketCategory.DELIVERY,
            "계정", TicketCategory.ACCOUNT, "로그인", TicketCategory.ACCOUNT,
            "주문", TicketCategory.ORDER,
            "결제", TicketCategory.PAYMENT);

    private final JsonMapper jsonMapper;

    public ClassificationParser(JsonMapper jsonMapper) {
        this.jsonMapper = jsonMapper;
    }

    public Result parse(String llmText) {
        if (llmText == null || llmText.isBlank()) {
            throw new AiResponseException("분류 결과가 비어 있습니다.");
        }
        JsonNode root;
        try {
            root = jsonMapper.readTree(stripCodeFence(llmText));
        } catch (JacksonException e) {
            throw new AiResponseException("분류 결과가 JSON 이 아닙니다.");
        }
        String reason = text(root, "reason");
        if (reason == null || reason.isBlank()) {
            throw new AiResponseException("분류 근거(reason)가 없습니다.");
        }
        return new Result(category(text(root, "category")), urgency(text(root, "urgency")), reason.strip());
    }

    /** ```json\n{...}\n``` → {...} */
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

    static TicketCategory category(String value) {
        if (value == null) return TicketCategory.OTHER;
        String v = value.strip();
        try {
            return TicketCategory.valueOf(v.toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException e) {
            return KOREAN.entrySet().stream()
                    .filter(entry -> v.contains(entry.getKey()))
                    .map(Map.Entry::getValue)
                    .findFirst()
                    .orElse(TicketCategory.OTHER);
        }
    }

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
