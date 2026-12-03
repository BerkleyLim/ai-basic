/**
 * OpenAI 호환 스트리밍 응답(SSE) 한 줄을 해석한다 (step02, = Java 의 SseChunkParser).
 *
 * 스트리밍(stream=true)으로 부르면 응답이 줄 단위로 흘러온다:
 *   data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
 *   data: {"choices":[{"delta":{"content":"하세요"},"finish_reason":null}]}
 *   data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
 *   data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}   ← stream_options.include_usage
 *   data: [DONE]
 * 빈 줄, "data:" 가 아닌 줄(주석 ": ping", "event: ..." 등)은 무시한다 → null.
 *
 * 네트워크 없이 문자열만 다루는 순수 함수라 단위 테스트하기 쉽다 (node/practice step02 의 실습 대상).
 * Java 의 Optional<Chunk> 대신 `Chunk | null` 을 돌려준다.
 */
export interface Chunk {
  content: string | null;
  finishReason: string | null;
  promptTokens: number | null;
  completionTokens: number | null;
  /** true 면 스트림 끝([DONE]) */
  done: boolean;
}

export class SseChunkParser {
  parse(line: string | null | undefined): Chunk | null {
    if (line == null || !line.startsWith('data:')) {
      return null; // 빈 줄, 주석, event: 줄 등
    }
    const data = line.slice('data:'.length).trim();
    if (data === '') {
      return null;
    }
    if (data === '[DONE]') {
      return { content: null, finishReason: null, promptTokens: null, completionTokens: null, done: true };
    }

    const root = JSON.parse(data) as {
      choices?: { delta?: { content?: unknown }; finish_reason?: unknown }[];
      usage?: { prompt_tokens?: unknown; completion_tokens?: unknown } | null;
    };
    const choice = root.choices?.[0];
    const content = typeof choice?.delta?.content === 'string' ? choice.delta.content : null;
    const finishReason = typeof choice?.finish_reason === 'string' ? choice.finish_reason : null;

    let promptTokens: number | null = null;
    let completionTokens: number | null = null;
    if (root.usage && typeof root.usage === 'object') {
      promptTokens = toNumber(root.usage.prompt_tokens);
      completionTokens = toNumber(root.usage.completion_tokens);
    }
    return { content, finishReason, promptTokens, completionTokens, done: false };
  }
}

/** Jackson 의 asLong() 처럼: 숫자가 아니면 0 */
function toNumber(value: unknown): number {
  return typeof value === 'number' ? value : 0;
}
