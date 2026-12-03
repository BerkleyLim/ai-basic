/**
 * 문의 분류 타입 (step03).
 *
 * Java enum 대신 `as const` 배열 + 유니온 타입. 배열은 런타임 값이라 JSON 스키마의 enum 에 그대로 쓰고,
 * 타입(TicketCategory)은 컴파일 때 검사한다 → 값 목록이 한 곳에만 있다.
 */
export const TICKET_CATEGORIES = ['REFUND', 'DELIVERY', 'ACCOUNT', 'ORDER', 'PAYMENT', 'OTHER'] as const;
// 환불·반품 / 배송 / 계정·로그인 / 주문·단체 주문 / 결제·영수증 / 기타
export type TicketCategory = (typeof TICKET_CATEGORIES)[number];

/** HIGH = 오늘 처리해야 함 (돈·로그인 불가·장기 지연) */
export const URGENCIES = ['HIGH', 'NORMAL', 'LOW'] as const;
export type Urgency = (typeof URGENCIES)[number];

/** 응답 DTO (= ClassificationDto). 테이블 support_node.ticket_classification 한 행. */
export interface Classification {
  ticketId: number;
  category: TicketCategory;
  urgency: Urgency;
  reason: string;
  /** 어떤 모델이 분류했나 (모델 교체 후 같은 문의로 비교하려고) */
  model: string;
  classifiedAt: Date;
}
