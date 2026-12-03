/**
 * Step04 실습: 업무 규칙은 LLM 이 아니라 코드로 — 주문 → "사실" 문장
 *
 * 배경: 05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
 *       그래서 경과일과 규정 적용은 코드가 계산하고, LLM 에는 결과 문장만 넘긴다.
 * 규정: 결제 후 7일 넘게 미출고 → 배송비 없이 취소 / 단순 변심 환불 = 수령 후 7일 이내 / 하자 환불 = 수령 후 30일 이내
 *
 * 할 일: TODO 를 채워서 test/step04/orderFacts.test.ts 를 전부 초록으로.
 *   npx vitest run test/step04
 * 막히면: solutions/step04/orderFacts.ts,
 *        완성본: node/support-assistant/src/assistant/order/orderFacts.ts
 */

export const STATUSES = ['PREPARING', 'DELAYED', 'SHIPPING', 'DELIVERED'] as const;
export type Status = (typeof STATUSES)[number];

/** 날짜는 'YYYY-MM-DD' 문자열 (= Java LocalDate). JS Date 는 시간대가 끼어드는 "시각" 이라 쓰지 않는다 */
export interface Order {
  id: number;
  status: Status;
  orderedAt: string;
  deliveredAt: string | null;
}

/** 두 날짜 사이 일수 (= ChronoUnit.DAYS.between). 이건 주어진 도구 — 고칠 필요 없다 */
export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000);
}

/** 결과 문장에 반드시 들어가야 하는 핵심 문구는 테스트를 보고 맞춘다. */
export function fact(o: Order, today: string): string {
  const sinceOrder = daysBetween(o.orderedAt, today);
  // TODO 1: PREPARING / DELAYED
  //   결제 후 7일 초과 → "결제 후 N일째 미출고 → 배송비 없이 주문 취소 가능"
  //   7일 이하        → "결제 후 N일째 미출고 → M일 남음"  (M = 7 - N)

  // TODO 2: SHIPPING → "배송 중 → 송장 조회 안내"

  // TODO 3: DELIVERED — 수령 후 경과일 = deliveredAt ~ today
  //   7일 이하  → "수령 N일째 → 단순 변심 환불 가능"
  //   30일 이하 → "수령 N일째 → 하자면 30일 이내라 환불 가능"
  //   그 이상   → "수령 N일째 → 하자 환불 기간(30일)도 지남"
  void sinceOrder;
  throw new Error('TODO');
}
