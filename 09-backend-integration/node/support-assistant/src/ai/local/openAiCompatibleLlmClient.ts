import { Agent, fetch, type Response } from 'undici';
import type { AppConfig } from '../../config';
import { log } from '../../log';
import { LlmCancelledError, LlmServerError, LlmUnavailableError } from '../errors';
import type { FinishReason, LlmClient, LlmRequest, LlmResult } from '../llmClient';
import { SseChunkParser } from './sseChunkParser';

type LocalProps = AppConfig['ai']['local'];

/**
 * 자체 LLM 클라이언트 (step01b, = Java 의 OpenAiCompatibleLlmClient).
 *
 * Ollama, vLLM 은 둘 다 "OpenAI 호환 API" (POST {baseUrl}/chat/completions) 를 제공한다.
 * → 이 클래스 하나로 개발(Ollama) / 운영(vLLM) 모두 사용. baseUrl 만 바꾼다.
 * SDK 없이 fetch 로 직접 부른다 (사내 다른 API 를 부르는 것과 똑같다).
 *
 * 타임아웃 (Spring 은 connectTimeout 5s + readTimeout 120s) → undici Agent 에 건다:
 *   - connect.timeout 5s       : 서버가 죽었거나 주소가 틀렸으면 빨리 실패
 *   - headersTimeout timeoutMs : 응답 헤더까지. 비스트리밍은 **생성이 다 끝나야** 헤더가 온다 → 사실상 생성 시간 제한
 *   - bodyTimeout   timeoutMs  : 본문 조각 사이 최대 대기. 스트리밍에서 "멈춘 생성" 을 잡는다 (전체 시간 제한이 아님)
 *
 * 왜 Node 내장 fetch 가 아니라 undici 패키지? 내장 fetch 도 undici 지만 headersTimeout 이 **300초로 고정**이다.
 * 실제로 부하 때 timeoutMs=600000 을 줘도 300초에 UND_ERR_HEADERS_TIMEOUT 으로 끊겼다 (step01 문서).
 */
export class OpenAiCompatibleLlmClient implements LlmClient {
  private readonly parser = new SseChunkParser();
  private readonly dispatcher: Agent;

  constructor(private readonly props: LocalProps) {
    // = HttpClient.newBuilder().connectTimeout(5s) + setReadTimeout(timeout). 커넥션 풀도 이 Agent 가 가진다.
    this.dispatcher = new Agent({
      connect: { timeout: 5_000 },
      headersTimeout: props.timeoutMs,
      bodyTimeout: props.timeoutMs,
    });
  }

  async generate(request: LlmRequest): Promise<LlmResult> {
    const started = Date.now();

    let body: ChatResponse;
    try {
      const res = await this.post(this.body(request, false));
      body = (await res.json()) as ChatResponse;
    } catch (err) {
      throw this.translate(err);
    }

    const choice = body.choices?.[0];
    if (!choice) throw new LlmServerError(502, 'LLM 응답이 비어 있습니다.');
    const inputTokens = body.usage?.prompt_tokens ?? 0;
    const outputTokens = body.usage?.completion_tokens ?? 0;

    // 운영 관점: 요청마다 모델, 토큰, 지연시간을 한 줄로 남긴다 (07 LLMOps 에서 지표로 발전)
    log.info(
      `llm provider=local model=${body.model} in=${inputTokens} out=${outputTokens} ` +
        `finish=${choice.finish_reason} elapsedMs=${Date.now() - started}`,
    );
    return {
      text: choice.message?.content ?? '',
      finishReason: toFinishReason(choice.finish_reason),
      model: body.model ?? this.props.model,
      inputTokens,
      outputTokens,
    };
  }

  /**
   * 진짜 스트리밍 (step02). stream=true 로 요청하고 응답 본문(ReadableStream)을 줄 단위로 잘라 onToken 으로 넘긴다.
   * TTFT(첫 글자까지 시간)를 로그로 남긴다 — 사용자가 "느리다" 고 느끼는 지점.
   * signal: 상담원이 연결을 끊으면 abort → fetch 가 소켓을 닫음 → Ollama 가 생성을 멈춘다.
   */
  async stream(request: LlmRequest, onToken: (token: string) => void, signal?: AbortSignal): Promise<LlmResult> {
    const started = Date.now();
    let text = '';
    let finish: string | null = null;
    let inputTokens = 0;
    let outputTokens = 0;
    let firstTokenAt = -1;

    const handleLine = (line: string) => {
      const chunk = this.parser.parse(line);
      if (!chunk) return;
      if (chunk.content) {
        if (firstTokenAt < 0) firstTokenAt = Date.now();
        text += chunk.content;
        onToken(chunk.content);
      }
      if (chunk.finishReason) finish = chunk.finishReason;
      if (chunk.promptTokens != null) inputTokens = chunk.promptTokens;
      if (chunk.completionTokens != null) outputTokens = chunk.completionTokens;
    };

    try {
      const res = await this.post(
        { ...this.body(request, true), stream_options: { include_usage: true } }, // 마지막 줄에 토큰 수
        signal,
      );
      if (!res.body) throw new LlmServerError(502, 'LLM 스트리밍 응답 본문이 없습니다.');

      // 네트워크 조각(chunk) 경계 ≠ 줄 경계. 한글 한 글자(UTF-8 3바이트)가 두 조각에 걸칠 수도 있다.
      //   → TextDecoder(stream: true) 로 바이트를 이어서 해석하고, 버퍼에 모았다가 '\n' 단위로 자른다.
      const decoder = new TextDecoder();
      const reader = res.body.getReader();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newline: number;
        while ((newline = buffer.indexOf('\n')) >= 0) {
          handleLine(buffer.slice(0, newline).replace(/\r$/, ''));
          buffer = buffer.slice(newline + 1);
        }
      }
      buffer += decoder.decode();
      if (buffer) handleLine(buffer);
    } catch (err) {
      throw this.translate(err, signal);
    }

    const ttft = firstTokenAt < 0 ? -1 : firstTokenAt - started;
    log.info(
      `llm provider=local stream=true model=${this.props.model} in=${inputTokens} out=${outputTokens} ` +
        `finish=${finish} ttftMs=${ttft} elapsedMs=${Date.now() - started}`,
    );
    return {
      text,
      finishReason: toFinishReason(finish),
      model: this.props.model,
      inputTokens,
      outputTokens,
    };
  }

  /** POST /chat/completions. 4xx/5xx 는 LlmServerError (예: 모델 이름 틀림 404, 서버 오류 500) */
  private async post(body: object, signal?: AbortSignal): Promise<Response> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (this.props.apiKey) headers.Authorization = `Bearer ${this.props.apiKey}`; // vLLM --api-key (Ollama 는 없음)

    const res = await fetch(`${this.props.baseUrl}/chat/completions`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal,
      dispatcher: this.dispatcher,
    });
    if (!res.ok) {
      throw new LlmServerError(res.status, await res.text().catch(() => ''));
    }
    return res;
  }

  private body(request: LlmRequest, stream: boolean): ChatRequest {
    const body: ChatRequest = {
      model: this.props.model,
      messages: [
        { role: 'system', content: request.system },
        { role: 'user', content: request.userMessage },
      ],
      max_tokens: this.props.maxTokens,
      stream,
    };
    // step03: 구조화 출력. Ollama/vLLM 은 이 스키마로 생성 자체를 제한한다 (문법 기반 디코딩).
    if (request.jsonSchema) {
      body.response_format = {
        type: 'json_schema',
        json_schema: { name: 'result', strict: true, schema: request.jsonSchema },
      };
    }
    return body;
  }

  /**
   * fetch 에러 → 운영 관점의 에러로 (Spring 의 ResourceAccessException → 503, RestClientResponseException → 502).
   * fetch 는 네트워크 오류를 TypeError('fetch failed' / 'terminated') 로 던지고, 진짜 원인은 err.cause.code 에 넣는다.
   *   - 클라이언트가 끊음 (signal)                                       → LlmCancelledError (응답할 곳 없음)
   *   - UND_ERR_HEADERS_TIMEOUT / UND_ERR_BODY_TIMEOUT / CONNECT_TIMEOUT → 시간 초과 503
   *   - ECONNREFUSED, ENOTFOUND, 연결 끊김                               → 연결 실패 503
   */
  private translate(err: unknown, clientSignal?: AbortSignal): Error {
    if (err instanceof LlmServerError) return err;
    if (clientSignal?.aborted) return new LlmCancelledError('클라이언트가 연결을 끊어 LLM 호출을 취소했습니다.');
    if (err instanceof TypeError) {
      const cause = (err as { cause?: { code?: string; message?: string } }).cause;
      const code = cause?.code ?? cause?.message ?? err.message;
      if (code.includes('TIMEOUT')) {
        return new LlmUnavailableError(`LLM 응답 시간 초과 (${this.props.timeoutMs}ms, ${code}): ${this.props.baseUrl}`);
      }
      return new LlmUnavailableError(`LLM 서버 연결 실패: ${this.props.baseUrl} (${code})`);
    }
    return err instanceof Error ? err : new Error(String(err));
  }
}

function toFinishReason(finishReason: string | null | undefined): FinishReason {
  switch (finishReason) {
    case 'stop':
      return 'STOP';
    case 'length':
      return 'LENGTH';
    case 'content_filter':
      return 'REFUSAL';
    default:
      return 'OTHER';
  }
}

// ---- OpenAI 호환 API 요청/응답 JSON (필요한 필드만) ----

interface ChatRequest {
  model: string;
  messages: { role: 'system' | 'user' | 'assistant'; content: string }[];
  max_tokens: number;
  stream: boolean;
  response_format?: {
    type: 'json_schema';
    json_schema: { name: string; strict: boolean; schema: Record<string, unknown> };
  };
}

interface ChatResponse {
  model?: string;
  choices?: { message?: { content?: string }; finish_reason?: string }[];
  usage?: { prompt_tokens?: number; completion_tokens?: number };
}
