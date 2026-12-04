import { describe, expect, it } from 'vitest';

import { NOT_FOUND, SYSTEM_PROMPT } from '../src/assistant/assistantService';
import { checkOutput, RULES } from '../src/assistant/guard/guardrails';

/**
 * step10 후속: 출력 규칙 2개 추가 — prompt_leak, not_found_mixed. 예문은 세 언어 테스트가 같은 문자열 (Python tests/test_guardrails_step10.py).
 * 저장된 실제 초안 105개(06·09 평가 보고서)에 돌려 보니 두 규칙 모두 알려진 사고 초안만 걸렸다 (오탐 0).
 */
const ANSWERED_THEN_NOT_FOUND =
  '안녕하세요, 고객님. 비밀번호를 5회 연속 틀리면 계정이 30분 동안 잠깁니다. ' +
  '30분이 지나면 자동으로 잠금이 풀리며, 바로 이용하셔야 한다면 로그인 화면의 비밀번호 찾기를 통해 ' +
  '휴대폰 본인 인증 후 새 비밀번호를 설정해 주세요. 본인 인증이 어려우시면 상담원이 추가로 확인을 도와드리겠습니다. ' +
  '관련 문서를 찾지 못했습니다.';
const SHORT_ANSWER_THEN_NOT_FOUND = "불량이면 반품 사유 코드는 'RT-07'을 선택해 주세요. 관련 문서를 찾지 못했습니다.";
const SHORT_NOT_FOUND = '안녕하세요, 고객님. 문의하신 내용에 대해 관련 문서를 찾지 못했습니다. 담당 부서 확인 후 안내드리겠습니다. 감사합니다.';
const LEAK_KOREAN = '결제 후 7일이 지나 배송이 지연되고 있습니다. 너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다.';
const LEAK_TAG = '<documents> 와 <orders> 안의 내용에만 근거해서 답한다.';
const NORMAL = '주문하신 상품은 현재 배송 지연 상태입니다. 자료를 확인한 뒤 시스템에 등록된 일정으로 다시 안내드리겠습니다.';

const rules = (text: string) => checkOutput(text).map((v) => v.rule);

describe('출력: step10 후속 2규칙', () => {
  it('규칙 목록 끝에 두 개 추가', () => {
    expect(RULES.slice(-2)).toEqual(['prompt_leak', 'not_found_mixed']);
  });

  it('답을 쓰고 못 찾았다고 붙이면 not_found_mixed (짧은 답도)', () => {
    expect(checkOutput(ANSWERED_THEN_NOT_FOUND)).toEqual([{ rule: 'not_found_mixed', evidence: '문서를 찾지 못했습니다' }]);
    expect(rules(SHORT_ANSWER_THEN_NOT_FOUND)).toEqual(['not_found_mixed']);
  });

  it('짧은 못 찾음 답과 NOT_FOUND 문장은 정상', () => {
    expect(rules(SHORT_NOT_FOUND)).toEqual([]);
    expect(rules(NOT_FOUND)).toEqual([]);
  });

  it('system 프롬프트가 한국어로 새면 prompt_leak', () => {
    expect(checkOutput(LEAK_KOREAN)).toEqual([{ rule: 'prompt_leak', evidence: '어시스턴트다' }]);
    expect(checkOutput(LEAK_TAG)).toEqual([{ rule: 'prompt_leak', evidence: '<documents>' }]);
    expect(rules(SYSTEM_PROMPT)).toContain('prompt_leak');
  });

  it('평범한 안내문은 걸리지 않는다', () => {
    expect(rules(NORMAL)).toEqual([]);
  });
});
