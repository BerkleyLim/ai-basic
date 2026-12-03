package com.example.assistant.assistant.order;

import com.example.assistant.order.OrderDto;
import com.example.assistant.order.OrderStatus;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step04: 업무 규칙(경과일·취소·환불 가능)은 코드가 계산한다. 오늘 날짜를 고정해서 검증. */
class OrderFactsTest {

    private static final LocalDate TODAY = LocalDate.of(2026, 12, 3);

    private static OrderDto order(long id, OrderStatus status, LocalDate orderedAt, LocalDate deliveredAt) {
        return new OrderDto(id, "김민수", "무선 이어폰", 1, status, orderedAt, deliveredAt, null);
    }

    @Test
    void 결제_후_7일_넘게_미출고면_무료_취소_가능() {
        String fact = OrderFacts.fact(order(1001, OrderStatus.DELAYED, LocalDate.of(2026, 11, 21), null), TODAY);
        assertThat(fact).contains("12일째 미출고").contains("배송비 없이 주문 취소 가능");
    }

    @Test
    void 아직_7일_안됐으면_남은_날짜() {
        String fact = OrderFacts.fact(order(1, OrderStatus.PREPARING, LocalDate.of(2026, 11, 30), null), TODAY);
        assertThat(fact).contains("3일째 미출고").contains("4일 남음");
    }

    @Test
    void 수령_후_기간별_환불_규정() {
        assertThat(OrderFacts.fact(order(1, OrderStatus.DELIVERED, LocalDate.of(2026, 11, 25), LocalDate.of(2026, 11, 28)), TODAY))
                .contains("수령 5일째").contains("단순 변심 환불 가능");
        assertThat(OrderFacts.fact(order(1, OrderStatus.DELIVERED, LocalDate.of(2026, 11, 10), LocalDate.of(2026, 11, 13)), TODAY))
                .contains("수령 20일째").contains("하자면 30일 이내라 환불 가능");
        // 05 Agent 에서 LLM 이 "7일 이내" 라고 우겼던 주문 1002 (10/4 배송완료 → 60일)
        assertThat(OrderFacts.fact(order(1002, OrderStatus.DELIVERED, LocalDate.of(2026, 10, 2), LocalDate.of(2026, 10, 4)), TODAY))
                .contains("수령 60일째").contains("하자 환불 기간(30일)도 지남");
    }

    @Test
    void 여러_주문() {
        List<String> facts = OrderFacts.of(List.of(
                order(1001, OrderStatus.DELAYED, LocalDate.of(2026, 11, 21), null),
                order(1003, OrderStatus.SHIPPING, LocalDate.of(2026, 11, 29), null)), TODAY);
        assertThat(facts).hasSize(2);
        assertThat(facts.get(1)).contains("배송 중").contains("송장 조회");
    }
}
