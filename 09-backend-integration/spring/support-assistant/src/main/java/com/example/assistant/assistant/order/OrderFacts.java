package com.example.assistant.assistant.order;

import com.example.assistant.order.OrderDto;
import com.example.assistant.order.OrderStatus;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.List;

/**
 * 주문 → "사실" 문장 (step04). **날짜 계산·업무 규칙은 LLM 이 아니라 코드가** 한다.
 *
 * 05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
 * 그래서 경과일과 규정 적용 결과를 여기서 계산하고, LLM 에는 결과 문장만 넘긴다 → LLM 은 글쓰기만.
 *
 * 규정 (04 sample_docs): 결제 후 7일 넘게 출고 안 되면 배송비 없이 취소 / 단순 변심 환불은 수령 후 7일 /
 * 하자 환불은 수령 후 30일.
 * 오늘 날짜를 인자로 받는 순수 함수 → 단위 테스트에서 날짜를 고정할 수 있다 (spring/practice step04 의 실습 대상).
 */
public final class OrderFacts {

    static final int FREE_CANCEL_DAYS = 7;
    static final int CHANGE_OF_MIND_DAYS = 7;
    static final int DEFECT_DAYS = 30;

    private OrderFacts() {
    }

    public static List<String> of(List<OrderDto> orders, LocalDate today) {
        return orders.stream().map(o -> fact(o, today)).toList();
    }

    static String fact(OrderDto o, LocalDate today) {
        String head = "주문 %d (%s %d개, %s)".formatted(o.orderId(), o.item(), o.quantity(), korean(o.status()));
        long sinceOrder = ChronoUnit.DAYS.between(o.orderedAt(), today);
        return switch (o.status()) {
            case PREPARING, DELAYED -> sinceOrder > FREE_CANCEL_DAYS
                    ? head + ": 결제 후 %d일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**".formatted(sinceOrder)
                    : head + ": 결제 후 %d일째 미출고 → 7일이 지나면 배송비 없이 취소 가능 (아직 %d일 남음)"
                            .formatted(sinceOrder, FREE_CANCEL_DAYS - sinceOrder);
            case SHIPPING -> head + ": 배송 중 (결제 후 %d일) → 송장 조회 안내".formatted(sinceOrder);
            case DELIVERED -> {
                long sinceDelivery = ChronoUnit.DAYS.between(o.deliveredAt(), today);
                if (sinceDelivery <= CHANGE_OF_MIND_DAYS) {
                    yield head + ": 수령 %d일째 → 단순 변심 환불 가능 (7일 이내, 왕복 배송비 고객 부담)".formatted(sinceDelivery);
                }
                if (sinceDelivery <= DEFECT_DAYS) {
                    yield head + ": 수령 %d일째 → 단순 변심 환불 기간(7일) 지남, **상품 하자면 30일 이내라 환불 가능**".formatted(sinceDelivery);
                }
                yield head + ": 수령 %d일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요".formatted(sinceDelivery);
            }
        };
    }

    private static String korean(OrderStatus s) {
        return switch (s) {
            case PREPARING -> "출고 전";
            case DELAYED -> "배송 지연";
            case SHIPPING -> "배송 중";
            case DELIVERED -> "배송 완료";
        };
    }
}
