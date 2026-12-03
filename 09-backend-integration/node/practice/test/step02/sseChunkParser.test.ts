import { describe, expect, it } from 'vitest';
import { SseChunkParser } from '../../src/step02/sseChunkParser';

/** Step02 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 step02 와 같은 6개) */
describe('step02 SseChunkParser', () => {
  const parser = new SseChunkParser();

  it('글자 조각을 꺼낸다', () => {
    const chunk = parser.parse('data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}');
    expect(chunk).not.toBeNull();
    expect(chunk?.content).toBe('안녕');
    expect(chunk?.finishReason).toBeNull();
    expect(chunk?.done).toBe(false);
  });

  it('종료 사유를 꺼낸다', () => {
    const chunk = parser.parse('data: {"choices":[{"delta":{},"finish_reason":"length"}]}');
    expect(chunk?.finishReason).toBe('length'); // 잘림 → 서비스는 422 로 처리 (step01)
    expect(chunk?.content).toBeNull();
  });

  it('마지막 usage 줄에서 토큰 수를 꺼낸다', () => {
    const chunk = parser.parse('data: {"choices":[],"usage":{"prompt_tokens":173,"completion_tokens":347}}');
    expect(chunk?.promptTokens).toBe(173);
    expect(chunk?.completionTokens).toBe(347);
  });

  it('[DONE] 은 끝 표시', () => {
    expect(parser.parse('data: [DONE]')?.done).toBe(true);
  });

  it('데이터가 아닌 줄은 무시한다', () => {
    expect(parser.parse('')).toBeNull();
    expect(parser.parse(': ping')).toBeNull();
    expect(parser.parse('event: message')).toBeNull();
    expect(parser.parse('data:   ')).toBeNull();
    expect(parser.parse(null)).toBeNull();
  });

  it('조각들을 이어 붙이면 전체 문장', () => {
    const lines = [
      'data: {"choices":[{"delta":{"content":"환불은 "}}]}',
      '',
      'data: {"choices":[{"delta":{"content":"7일 이내"}}]}',
      'data: {"choices":[{"delta":{"content":"입니다."},"finish_reason":"stop"}]}',
      'data: [DONE]',
    ];
    let text = '';
    for (const line of lines) {
      const content = parser.parse(line)?.content;
      if (content) text += content;
    }
    expect(text).toBe('환불은 7일 이내입니다.');
  });
});
