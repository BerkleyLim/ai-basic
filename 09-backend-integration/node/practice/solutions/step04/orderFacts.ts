/**
 * Step04 정답 (src/step04/orderFacts.ts 에 통째로 복사해도 테스트가 통과한다).
 * 완성본은 문장에 상품·수량·상태(head)와 "아직 N일 남음" 같은 설명을 더 붙인다 → support-assistant/src/assistant/order/orderFacts.ts
 */

export const STATUSES = ['PREPARING', 'DELAYED', 'SHIPPING', 'DELIVERED'] as const;
export type Status = (typeof STATUSES)[number];

export interface Order {
  id: number;
  status: Status;
  orderedAt: string;
  deliveredAt: string | null;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000);
}

export function fact(o: Order, today: string): string {
  const sinceOrder = daysBetween(o.orderedAt, today);
  switch (o.status) {
    case 'PREPARING':
    case 'DELAYED':
      return sinceOrder > 7
        ? `주문 ${o.id}: 결제 후 ${sinceOrder}일째 미출고 → 배송비 없이 주문 취소 가능`
        : `주문 ${o.id}: 결제 후 ${sinceOrder}일째 미출고 → ${7 - sinceOrder}일 남음`;
    case 'SHIPPING':
      return `주문 ${o.id}: 배송 중 → 송장 조회 안내`;
    case 'DELIVERED': {
      // deliveredAt 이 null 이면 계산할 수 없다 → 타입이 null 을 막으라고 알려 준다 (Java 는 실행 중 NPE)
      if (o.deliveredAt === null) return `주문 ${o.id}: 배송완료일 정보 없음`;
      const sinceDelivery = daysBetween(o.deliveredAt, today);
      if (sinceDelivery <= 7) return `주문 ${o.id}: 수령 ${sinceDelivery}일째 → 단순 변심 환불 가능`;
      if (sinceDelivery <= 30) return `주문 ${o.id}: 수령 ${sinceDelivery}일째 → 하자면 30일 이내라 환불 가능`;
      return `주문 ${o.id}: 수령 ${sinceDelivery}일째 → 하자 환불 기간(30일)도 지남`;
    }
  }
}
