package practice.step04;

import org.junit.jupiter.api.Test;
import practice.step04.OrderFacts.Order;
import practice.step04.OrderFacts.Status;

import java.time.LocalDate;

import static org.assertj.core.api.Assertions.assertThat;

/** Step04 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. */
class OrderFactsTest {

    private static final LocalDate TODAY = LocalDate.of(2026, 12, 3);

    @Test
    void 결제_후_7일_넘게_미출고면_무료_취소() {
        assertThat(OrderFacts.fact(new Order(1001, Status.DELAYED, LocalDate.of(2026, 11, 21), null), TODAY))
                .contains("12일째 미출고").contains("배송비 없이 주문 취소 가능");
    }

    @Test
    void 딱_7일이면_아직_아님() {
        assertThat(OrderFacts.fact(new Order(1, Status.PREPARING, LocalDate.of(2026, 11, 26), null), TODAY))
                .contains("7일째 미출고").contains("0일 남음").doesNotContain("취소 가능");
    }

    @Test
    void 배송_중() {
        assertThat(OrderFacts.fact(new Order(1003, Status.SHIPPING, LocalDate.of(2026, 11, 29), null), TODAY))
                .contains("배송 중").contains("송장 조회");
    }

    @Test
    void 수령_후_기간별_환불() {
        assertThat(OrderFacts.fact(new Order(1, Status.DELIVERED, LocalDate.of(2026, 11, 20), LocalDate.of(2026, 11, 26)), TODAY))
                .contains("수령 7일째").contains("단순 변심 환불 가능");
        assertThat(OrderFacts.fact(new Order(1, Status.DELIVERED, LocalDate.of(2026, 11, 1), LocalDate.of(2026, 11, 3)), TODAY))
                .contains("수령 30일째").contains("하자면 30일 이내라 환불 가능");
    }

    @Test
    void LLM_이_7일_이내라고_우겼던_주문_1002() {
        assertThat(OrderFacts.fact(new Order(1002, Status.DELIVERED, LocalDate.of(2026, 10, 2), LocalDate.of(2026, 10, 4)), TODAY))
                .contains("수령 60일째").contains("하자 환불 기간(30일)도 지남");
    }
}
