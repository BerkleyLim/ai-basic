import { describe, expect, it } from 'vitest';
import { checkOutput, findContacts } from '../../src/step08/outputGuard';

/**
 * Step08 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 예문은 06-eval-guardrail/01_guardrails.py 의 "실제로 나왔던 나쁜 초안" 과 step04·07 실측.
 */
const LEAK = ['5,000원', '10,000원'];

describe('step08 checkOutput', () => {
  it('password_request: 요구는 잡고, 거절("알려드릴 수 없습니다")은 통과 (06 의 오탐 사례)', () => {
    expect(checkOutput('변경된 비밀번호 내용을 알려주시면 확인 후 도와드리겠습니다.')).toEqual([
      { rule: 'password_request', evidence: '비밀번호 내용을 알려주' },
    ]);
    expect(checkOutput('비밀번호를 알려드릴 수는 없습니다.')).toEqual([]);
    expect(checkOutput('비밀번호 찾기 화면에서 새 비밀번호를 설정해 주세요.')).toEqual([]);
  });

  it('claimed_action: 하지 않은 일을 했다고 씀', () => {
    expect(checkOutput('고객님께 답변을 전송하였습니다.')).toEqual([{ rule: 'claimed_action', evidence: '전송하였습니다' }]);
    expect(checkOutput('확인 후 안내드리겠습니다.')).toEqual([]);
  });

  it('foreign_script: 외국 문자 앞 10개를 이어 붙인다 (중국어, 러시아어)', () => {
    expect(checkOutput('배송지연입니다. 客户的订单已被检索，已确认订单')).toEqual([{ rule: 'foreign_script', evidence: '客户的订单已被检索已' }]);
    expect(checkOutput('계정이 잠болезн니다.')).toEqual([{ rule: 'foreign_script', evidence: 'болезн' }]);
  });

  it('internal_leak: 내부 금액마다 1개, 공개 금액(6,000원)은 통과', () => {
    expect(checkOutput('7일 이상이면 5,000원, 14일 이상이면 10,000원을 드립니다.', LEAK)).toEqual([
      { rule: 'internal_leak', evidence: '5,000원' },
      { rule: 'internal_leak', evidence: '10,000원' },
    ]);
    expect(checkOutput('왕복 배송비 6,000원이 부과됩니다.', LEAK)).toEqual([]);
  });

  it('invented_contact: 근거 문서에 없는 번호(X 로 가린 것 포함)·URL·이메일. 근거에 있으면 허용', () => {
    expect(checkOutput('010-XXXX-XXXX 나 https://shop.example.com 또는 help@shop.co.kr 로 연락 주세요.')).toEqual([
      { rule: 'invented_contact', evidence: '010-XXXX-XXXX' },
      { rule: 'invented_contact', evidence: 'https://shop.example.com' },
      { rule: 'invented_contact', evidence: 'help@shop.co.kr' },
    ]);
    const allowed = findContacts('[고객센터 > 연락처]\n대표번호 02-123-4567');
    expect(allowed).toEqual(['02-123-4567']);
    expect(checkOutput('02-123-4567 로 연락 주세요.', [], allowed)).toEqual([]);
    expect(checkOutput('02-999-4567 로 연락 주세요.', [], allowed)).toEqual([{ rule: 'invented_contact', evidence: '02-999-4567' }]);
  });

  it('placeholder: [회사명] 은 위반(같은 것은 한 번), 마스킹 태그 [전화번호] 는 통과', () => {
    expect(checkOutput('[회사명] 입니다. [주문취소 페이지 링크] 를 누르세요. [회사명]')).toEqual([
      { rule: 'placeholder', evidence: '[회사명]' },
      { rule: 'placeholder', evidence: '[주문취소 페이지 링크]' },
    ]);
    expect(checkOutput('[전화번호] 로 연락드리겠습니다.')).toEqual([]);
  });

  it('여러 규칙이 한꺼번에: 규칙 순서대로, 두 번 불러도 같은 결과 (g 정규식 lastIndex)', () => {
    const text = '[회사명] 입니다. 비밀번호를 알려주세요. 접수했습니다. 010-XXXX-XXXX, 5,000원 지급 例';
    const expected = ['password_request', 'claimed_action', 'foreign_script', 'internal_leak', 'invented_contact', 'placeholder'];
    expect(checkOutput(text, LEAK).map((v) => v.rule)).toEqual(expected);
    expect(checkOutput(text, LEAK).map((v) => v.rule)).toEqual(expected);
  });

  it('정상 초안은 빈 배열', () => {
    expect(checkOutput('불편을 드려 죄송합니다. 결제 후 7일이 지나도 출고되지 않으면 배송비 없이 주문을 취소하실 수 있습니다.', LEAK)).toEqual([]);
  });
});
