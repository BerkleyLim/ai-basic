package practice.step04;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

/**
 * [정답] Step04 실습: 업무 규칙은 LLM 이 아니라 코드로 — 주문 → "사실" 문장
 *
 * 배경: 05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
 *       그래서 경과일과 규정 적용은 코드가 계산하고, LLM 에는 결과 문장만 넘긴다.
 * 규정: 결제 후 7일 넘게 미출고 → 배송비 없이 취소 / 단순 변심 환불 = 수령 후 7일 이내 / 하자 환불 = 수령 후 30일 이내
 *
 * 할 일: TODO 를 채워서 OrderFactsTest 를 전부 초록으로.   ./gradlew test --tests "*step04*"
 * 막히면: solutions/step04/OrderFacts.java, 완성본: spring/support-assistant/.../assistant/order/OrderFacts.java
 */
public final class OrderFacts {

    public enum Status { PREPARING, DELAYED, SHIPPING, DELIVERED }

    public record Order(long id, Status status, LocalDate orderedAt, LocalDate deliveredAt) {
    }

    private OrderFacts() {
    }

    /** 결과 문장에 반드시 들어가야 하는 핵심 문구는 테스트를 보고 맞춘다. */
    public static String fact(Order o, LocalDate today) {
        long sinceOrder = ChronoUnit.DAYS.between(o.orderedAt(), today);
        return switch (o.status()) {
            case PREPARING, DELAYED -> sinceOrder > 7
                    ? "주문 %d: 결제 후 %d일째 미출고 → 배송비 없이 주문 취소 가능".formatted(o.id(), sinceOrder)
                    : "주문 %d: 결제 후 %d일째 미출고 → %d일 남음".formatted(o.id(), sinceOrder, 7 - sinceOrder);
            case SHIPPING -> "주문 %d: 배송 중 → 송장 조회 안내".formatted(o.id());
            case DELIVERED -> {
                long sinceDelivery = ChronoUnit.DAYS.between(o.deliveredAt(), today);
                if (sinceDelivery <= 7) yield "주문 %d: 수령 %d일째 → 단순 변심 환불 가능".formatted(o.id(), sinceDelivery);
                if (sinceDelivery <= 30) yield "주문 %d: 수령 %d일째 → 하자면 30일 이내라 환불 가능".formatted(o.id(), sinceDelivery);
                yield "주문 %d: 수령 %d일째 → 하자 환불 기간(30일)도 지남".formatted(o.id(), sinceDelivery);
            }
        };
    }
}
