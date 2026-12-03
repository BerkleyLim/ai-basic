/**
 * Step02 실습: OpenAI 호환 스트리밍(SSE) 한 줄 해석기
 *
 * 스트리밍으로 LLM 을 부르면 응답이 줄 단위로 흘러온다:
 *   data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
 *   data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
 *   data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}
 *   data: [DONE]
 *
 * 할 일: TODO 를 채워서 test/step02/sseChunkParser.test.ts 를 전부 초록으로.
 *   npx vitest run test/step02
 * 막히면: solutions/step02/sseChunkParser.ts,
 *        완성본이 실제로 쓰는 곳: node/support-assistant/src/ai/local/openAiCompatibleLlmClient.ts 의 stream()
 *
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
    // TODO 1: line 이 null/undefined 이거나 "data:" 로 시작하지 않으면 null (빈 줄, ": ping", "event: ..." 는 무시)

    // TODO 2: "data:" 뒤를 잘라 trim → data. 비어 있으면 null

    // TODO 3: data 가 "[DONE]" 이면 done=true 인 Chunk (나머지 null)

    // TODO 4: JSON 해석  const root = JSON.parse(data)
    //   content      = root.choices?.[0]?.delta?.content   → 문자열이면 그대로, 아니면 null
    //   finishReason = root.choices?.[0]?.finish_reason    → 문자열이면 그대로, 아니면 null
    //   usage 가 객체면 prompt_tokens / completion_tokens (숫자가 아니면 0), 없으면 둘 다 null
    //   힌트: typeof x === 'string', 옵셔널 체이닝(?.) = Java 의 Optional.map 을 한 줄로

    void line; // (TODO 를 채우면 이 줄은 지운다 — 안 쓰는 매개변수 경고 막기용)
    return null;
  }
}
