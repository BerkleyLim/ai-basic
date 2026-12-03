/**
 * LLM 호출 인터페이스 (step01b, = Java 의 LlmClient).
 *
 * AssistantService 는 이 인터페이스만 안다. 실제 구현은 설정(AI_PROVIDER)으로 고른다 → ai/index.ts
 * JDBC 인터페이스와 같다: 드라이버(구현체)만 바꾸면 외부 API ↔ 사내 LLM 을 바꿀 수 있다.
 */
export interface LlmClient {
  generate(request: LlmRequest): Promise<LlmResult>;

  /**
   * 스트리밍 생성 (step02). 글자 조각이 생길 때마다 onToken, 끝나면 전체 결과.
   * 선택 메서드: TS 인터페이스에는 Java 의 default 메서드가 없어서, 없는 구현체는 streamOrOnce() 가 대신한다.
   * signal: 클라이언트가 연결을 끊으면 LLM 호출도 취소하려고 받는다.
   */
  stream?(request: LlmRequest, onToken: (token: string) => void, signal?: AbortSignal): Promise<LlmResult>;
}

/**
 * 요청: system 프롬프트 + 사용자 메시지 (+ 선택: 응답 JSON 스키마, step03).
 * jsonSchema 가 있으면 자체 LLM 구현체는 response_format=json_schema 로 보내 스키마에 맞는 JSON 만 나오게 한다.
 */
export interface LlmRequest {
  system: string;
  userMessage: string;
  jsonSchema?: Record<string, unknown>;
}

/** 응답: 제공자와 무관한 공통 형태 */
export interface LlmResult {
  text: string;
  finishReason: FinishReason;
  model: string;
  inputTokens: number;
  outputTokens: number;
}

/**
 * 왜 끝났나. 제공자마다 이름이 달라서 공통으로 맞춘다.
 *   OpenAI 호환 finish_reason : stop / length / content_filter
 *   Anthropic stop_reason     : end_turn / max_tokens / refusal
 */
export type FinishReason = 'STOP' | 'LENGTH' | 'REFUSAL' | 'OTHER';

/** Java 의 `default LlmResult stream(...)` 자리: 스트리밍 미지원 구현체는 한 번에 생성해서 한 조각으로 */
export async function streamOrOnce(
  client: LlmClient,
  request: LlmRequest,
  onToken: (token: string) => void,
  signal?: AbortSignal,
): Promise<LlmResult> {
  if (client.stream) return client.stream(request, onToken, signal);
  const result = await client.generate(request);
  onToken(result.text);
  return result;
}
