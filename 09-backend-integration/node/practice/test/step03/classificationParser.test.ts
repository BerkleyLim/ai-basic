import { describe, expect, it } from 'vitest';
import { ClassificationParser, InvalidResultError } from '../../src/step03/classificationParser';

/** Step03 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 step03 과 같은 5개) */
describe('step03 ClassificationParser', () => {
  const parser = new ClassificationParser();

  it('정상 JSON', () => {
    const r = parser.parse('{"category":"REFUND","urgency":"HIGH","reason":" 10일째 미수령 "}');
    expect(r.category).toBe('REFUND');
    expect(r.urgency).toBe('HIGH');
    expect(r.reason).toBe('10일째 미수령');
  });

  it('코드블록으로 감싼 JSON 과 소문자', () => {
    const r = parser.parse('```json\n{"category":"account","urgency":"low","reason":"로그인 불가"}\n```');
    expect(r.category).toBe('ACCOUNT');
    expect(r.urgency).toBe('LOW');
  });

  it('한국어 값', () => {
    expect(parser.parse('{"category":"배송 문의","urgency":"긴급","reason":"r"}').category).toBe('DELIVERY');
    expect(parser.parse('{"category":"로그인","urgency":"높음","reason":"r"}').urgency).toBe('HIGH');
  });

  it('모르는 값은 OTHER 와 NORMAL', () => {
    const r = parser.parse('{"category":"칭찬","urgency":"???","reason":"r"}');
    expect(r.category).toBe('OTHER');
    expect(r.urgency).toBe('NORMAL');
    expect(parser.parse('{"reason":"필드가 빠짐"}').category).toBe('OTHER');
  });

  it('쓸 수 없는 결과는 예외', () => {
    expect(() => parser.parse('분류: 환불')).toThrow(InvalidResultError);
    expect(() => parser.parse('{"category":"REFUND","urgency":"HIGH"}')).toThrow(InvalidResultError);
    expect(() => parser.parse('{"category":"REFUND","reason":"   "}')).toThrow(InvalidResultError);
    expect(() => parser.parse(null)).toThrow(InvalidResultError);
  });
});
