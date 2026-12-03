/**
 * 주문 (step04). **기존 주문 시스템**을 흉내 낸 조회 전용 샘플 — AI 쪽은 읽기만 한다.
 * 실무에서는 이 자리에 기존 주문 API·DB 뷰가 온다 (DESIGN.md: 문의·주문 조회는 조회 전용).
 * 테이블: support_node.customer_order (Spring 의 support.customer_order 와 같은 모양, 스키마만 분리)
 */

export const ORDER_STATUSES = [
  'PREPARING', // 출고 전
  'DELAYED', // 배송 지연 (출고 지연)
  'SHIPPING', // 배송 중
  'DELIVERED', // 배송 완료
] as const;
export type OrderStatus = (typeof ORDER_STATUSES)[number];

/**
 * 날짜는 'YYYY-MM-DD' 문자열 (= Java LocalDate). JS Date 는 "시각" 이라 시간대가 끼어든다 → db/pool.ts 참고.
 * 응답 DTO (= OrderDto). 필드 이름은 Spring 과 같다.
 */
export type LocalDate = string;

export interface Order {
  orderId: number; // 주문번호 (1001 ...) — 기존 시스템의 번호를 그대로
  customerName: string;
  item: string;
  quantity: number;
  status: OrderStatus;
  orderedAt: LocalDate;
  deliveredAt: LocalDate | null; // 배송완료일 (배송 전이면 null)
  carrierNote: string | null;
}
