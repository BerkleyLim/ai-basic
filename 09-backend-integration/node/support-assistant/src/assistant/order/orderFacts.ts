import type { LocalDate, Order, OrderStatus } from '../../order/order';

/**
 * 주문 → "사실" 문장 (step04, = OrderFacts.java). **날짜 계산·업무 규칙은 LLM 이 아니라 코드가** 한다.
 *
 * 05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
 * 그래서 경과일과 규정 적용 결과를 여기서 계산하고, LLM 에는 결과 문장만 넘긴다 → LLM 은 글쓰기만.
 *
 * 규정 (04 sample_docs): 결제 후 7일 넘게 출고 안 되면 배송비 없이 취소 / 단순 변심 환불은 수령 후 7일 /
 * 하자 환불은 수령 후 30일.
 * 오늘 날짜를 인자로 받는 순수 함수 → 단위 테스트에서 날짜를 고정할 수 있다 (node/practice step04 의 실습 대상).
 */
export const FREE_CANCEL_DAYS = 7;
export const CHANGE_OF_MIND_DAYS = 7;
export const DEFECT_DAYS = 30;

/** 필요한 필드만 받는다 (테스트에서 주문을 만들기 쉽게) */
export type OrderForFacts = Pick<Order, 'orderId' | 'item' | 'quantity' | 'status' | 'orderedAt' | 'deliveredAt'>;

export function orderFacts(orders: OrderForFacts[], today: LocalDate): string[] {
  return orders.map((o) => fact(o, today));
}

export function fact(o: OrderForFacts, today: LocalDate): string {
  const head = `주문 ${o.orderId} (${o.item} ${o.quantity}개, ${KOREAN[o.status]})`;
  const sinceOrder = daysBetween(o.orderedAt, today);
  switch (o.status) {
    case 'PREPARING':
    case 'DELAYED':
      return sinceOrder > FREE_CANCEL_DAYS
        ? `${head}: 결제 후 ${sinceOrder}일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**`
        : `${head}: 결제 후 ${sinceOrder}일째 미출고 → 7일이 지나면 배송비 없이 취소 가능 (아직 ${FREE_CANCEL_DAYS - sinceOrder}일 남음)`;
    case 'SHIPPING':
      return `${head}: 배송 중 (결제 후 ${sinceOrder}일) → 송장 조회 안내`;
    case 'DELIVERED': {
      if (o.deliveredAt === null) return `${head}: 배송완료일 정보 없음 → 담당자 확인 필요`; // Java 는 여기서 NPE
      const sinceDelivery = daysBetween(o.deliveredAt, today);
      if (sinceDelivery <= CHANGE_OF_MIND_DAYS) {
        return `${head}: 수령 ${sinceDelivery}일째 → 단순 변심 환불 가능 (7일 이내, 왕복 배송비 고객 부담)`;
      }
      if (sinceDelivery <= DEFECT_DAYS) {
        return `${head}: 수령 ${sinceDelivery}일째 → 단순 변심 환불 기간(7일) 지남, **상품 하자면 30일 이내라 환불 가능**`;
      }
      return `${head}: 수령 ${sinceDelivery}일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요`;
    }
  }
}

/**
 * 두 날짜 사이 일수 (= ChronoUnit.DAYS.between). 'YYYY-MM-DD' 를 **UTC 자정**으로 읽어 빼면
 * 서머타임·시간대와 무관하게 정확히 하루 = 86,400,000ms 다.
 */
export function daysBetween(from: LocalDate, to: LocalDate): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000);
}

/** switch 대신 Record — 상태를 추가하면 여기서 컴파일 오류가 나서 빠뜨릴 수 없다 (= Java switch 식의 완전성 검사) */
const KOREAN: Record<OrderStatus, string> = {
  PREPARING: '출고 전',
  DELAYED: '배송 지연',
  SHIPPING: '배송 중',
  DELIVERED: '배송 완료',
};
