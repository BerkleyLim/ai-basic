import { describe, expect, it } from 'vitest';
import { fact } from '../../src/step04/orderFacts';

/** Step04 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 step04 와 같은 5개) */
const TODAY = '2026-12-03';

describe('step04 orderFacts', () => {
  it('결제 후 7일 넘게 미출고면 무료 취소', () => {
    const f = fact({ id: 1001, status: 'DELAYED', orderedAt: '2026-11-21', deliveredAt: null }, TODAY);
    expect(f).toContain('12일째 미출고');
    expect(f).toContain('배송비 없이 주문 취소 가능');
  });

  it('딱 7일이면 아직 아님', () => {
    const f = fact({ id: 1, status: 'PREPARING', orderedAt: '2026-11-26', deliveredAt: null }, TODAY);
    expect(f).toContain('7일째 미출고');
    expect(f).toContain('0일 남음');
    expect(f).not.toContain('취소 가능');
  });

  it('배송 중', () => {
    const f = fact({ id: 1003, status: 'SHIPPING', orderedAt: '2026-11-29', deliveredAt: null }, TODAY);
    expect(f).toContain('배송 중');
    expect(f).toContain('송장 조회');
  });

  it('수령 후 기간별 환불', () => {
    const f1 = fact({ id: 1, status: 'DELIVERED', orderedAt: '2026-11-20', deliveredAt: '2026-11-26' }, TODAY);
    expect(f1).toContain('수령 7일째');
    expect(f1).toContain('단순 변심 환불 가능');
    const f2 = fact({ id: 1, status: 'DELIVERED', orderedAt: '2026-11-01', deliveredAt: '2026-11-03' }, TODAY);
    expect(f2).toContain('수령 30일째');
    expect(f2).toContain('하자면 30일 이내라 환불 가능');
  });

  it('LLM 이 7일 이내라고 우겼던 주문 1002', () => {
    const f = fact({ id: 1002, status: 'DELIVERED', orderedAt: '2026-10-02', deliveredAt: '2026-10-04' }, TODAY);
    expect(f).toContain('수령 60일째');
    expect(f).toContain('하자 환불 기간(30일)도 지남');
  });
});
