import { describe, expect, it } from 'vitest';
import { daysBetween, fact, orderFacts, type OrderForFacts } from '../src/assistant/order/orderFacts';
import type { OrderStatus } from '../src/order/order';

/** step04: 업무 규칙(경과일·취소·환불 가능)은 코드가 계산한다. 오늘 날짜를 고정해서 검증. (Spring OrderFactsTest 와 같은 4개 + 날짜 계산) */
const TODAY = '2026-12-03';

function order(orderId: number, status: OrderStatus, orderedAt: string, deliveredAt: string | null): OrderForFacts {
  return { orderId, item: '무선 이어폰', quantity: 1, status, orderedAt, deliveredAt };
}

describe('orderFacts', () => {
  it('결제 후 7일 넘게 미출고면 무료 취소 가능', () => {
    const f = fact(order(1001, 'DELAYED', '2026-11-21', null), TODAY);
    expect(f).toContain('12일째 미출고');
    expect(f).toContain('배송비 없이 주문 취소 가능');
  });

  it('아직 7일 안 됐으면 남은 날짜', () => {
    const f = fact(order(1, 'PREPARING', '2026-11-30', null), TODAY);
    expect(f).toContain('3일째 미출고');
    expect(f).toContain('4일 남음');
  });

  it('수령 후 기간별 환불 규정', () => {
    const f1 = fact(order(1, 'DELIVERED', '2026-11-25', '2026-11-28'), TODAY);
    expect(f1).toContain('수령 5일째');
    expect(f1).toContain('단순 변심 환불 가능');
    const f2 = fact(order(1, 'DELIVERED', '2026-11-10', '2026-11-13'), TODAY);
    expect(f2).toContain('수령 20일째');
    expect(f2).toContain('하자면 30일 이내라 환불 가능');
    // 05 Agent 에서 LLM 이 "7일 이내" 라고 우겼던 주문 1002 (10/4 배송완료 → 60일)
    const f3 = fact(order(1002, 'DELIVERED', '2026-10-02', '2026-10-04'), TODAY);
    expect(f3).toContain('수령 60일째');
    expect(f3).toContain('하자 환불 기간(30일)도 지남');
  });

  it('여러 주문', () => {
    const facts = orderFacts([order(1001, 'DELAYED', '2026-11-21', null), order(1003, 'SHIPPING', '2026-11-29', null)], TODAY);
    expect(facts).toHaveLength(2);
    expect(facts[1]).toContain('배송 중');
    expect(facts[1]).toContain('송장 조회');
  });

  it('날짜 계산: 월·연 경계, 서머타임과 무관 (Node 에서 추가)', () => {
    expect(daysBetween('2026-11-30', '2026-12-01')).toBe(1);
    expect(daysBetween('2026-12-31', '2027-01-01')).toBe(1);
    expect(daysBetween('2028-02-28', '2028-03-01')).toBe(2); // 윤년
    expect(daysBetween('2026-03-07', '2026-03-09')).toBe(2); // 미국 서머타임 시작 주말
  });
});
