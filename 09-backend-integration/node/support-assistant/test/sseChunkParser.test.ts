import { describe, expect, it } from 'vitest';
import { SseChunkParser } from '../src/ai/local/sseChunkParser';

/** step02: 스트리밍 한 줄 해석. 네트워크·LLM 없이 문자열만으로 검증한다. (Spring SseChunkParserTest 와 같은 4개) */
describe('SseChunkParser', () => {
  const parser = new SseChunkParser();

  it('글자 조각을 꺼낸다', () => {
    const chunk = parser.parse('data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}');
    expect(chunk?.content).toBe('안녕');
    expect(chunk?.finishReason).toBeNull();
    expect(chunk?.done).toBe(false);
  });

  it('종료 사유와 토큰 수를 꺼낸다', () => {
    expect(parser.parse('data: {"choices":[{"delta":{},"finish_reason":"stop"}]}')?.finishReason).toBe('stop');
    const usage = parser.parse('data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}');
    expect(usage?.promptTokens).toBe(120);
    expect(usage?.completionTokens).toBe(40);
    expect(usage?.content).toBeNull();
  });

  it('[DONE] 은 끝 표시', () => {
    expect(parser.parse('data: [DONE]')?.done).toBe(true);
  });

  it('데이터가 아닌 줄은 무시한다', () => {
    expect(parser.parse('')).toBeNull();
    expect(parser.parse(': ping')).toBeNull();
    expect(parser.parse('event: message')).toBeNull();
    expect(parser.parse(null)).toBeNull();
  });
});
