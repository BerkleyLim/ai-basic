/**
 * Step02 정답 (비교용 — 타입 검사·테스트 대상 아님).
 * src/step02/sseChunkParser.ts 에 그대로 복사해도 테스트가 통과한다.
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
    // 1. 데이터 줄만
    if (line == null || !line.startsWith('data:')) return null;

    // 2. "data:" 뒤
    const data = line.slice('data:'.length).trim();
    if (data === '') return null;

    // 3. 끝 표시
    if (data === '[DONE]') {
      return { content: null, finishReason: null, promptTokens: null, completionTokens: null, done: true };
    }

    // 4. JSON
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
      promptTokens = typeof root.usage.prompt_tokens === 'number' ? root.usage.prompt_tokens : 0;
      completionTokens = typeof root.usage.completion_tokens === 'number' ? root.usage.completion_tokens : 0;
    }
    return { content, finishReason, promptTokens, completionTokens, done: false };
  }
}
