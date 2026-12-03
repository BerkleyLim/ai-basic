import { describe, expect, it } from 'vitest';
import { ClassificationParser } from '../src/assistant/classify/classificationParser';
import { AiResponseError } from '../src/common/errors';

/** step03: LLM 분류 JSON 검증. LLM 없이 실제로 나올 법한 출력으로. (Spring ClassificationParserTest 와 같은 4개) */
describe('ClassificationParser', () => {
  const parser = new ClassificationParser();

  it('정상 JSON', () => {
    const r = parser.parse('{"category":"REFUND","urgency":"HIGH","reason":"10일째 미수령, 환불 요청"}');
    expect(r).toEqual({ category: 'REFUND', urgency: 'HIGH', reason: '10일째 미수령, 환불 요청' });
  });

  it('코드블록으로 감싼 JSON', () => {
    const r = parser.parse('```json\n{"category":"account","urgency":"normal","reason":"로그인 불가"}\n```');
    expect(r.category).toBe('ACCOUNT');
    expect(r.urgency).toBe('NORMAL');
  });

  it('한국어 값과 모르는 값', () => {
    expect(parser.parse('{"category":"배송 문의","urgency":"긴급","reason":"r"}').category).toBe('DELIVERY');
    expect(parser.parse('{"category":"칭찬","urgency":"?","reason":"r"}').category).toBe('OTHER');
    expect(parser.parse('{"category":"칭찬","urgency":"?","reason":"r"}').urgency).toBe('NORMAL');
  });

  it('깨진 JSON 과 근거 없음은 422 (AiResponseError)', () => {
    expect(() => parser.parse('분류: 환불')).toThrow(AiResponseError);
    expect(() => parser.parse('{"category":"REFUND","urgency":"HIGH"}')).toThrow(AiResponseError);
    expect(() => parser.parse('  ')).toThrow(AiResponseError);
    expect(() => parser.parse('123')).toThrow(AiResponseError); // JSON 이지만 객체가 아님 (Node 에서 추가)
  });
});
