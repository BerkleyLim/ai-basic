import { Agent, fetch } from 'undici';
import type { AppConfig } from '../../config';
import { log } from '../../log';
import type { EmbeddingClient } from '../embeddingClient';
import { EmbeddingDimensionError, EmbeddingServerError, EmbeddingUnavailableError } from '../errors';

type EmbeddingProps = AppConfig['embedding'];

/**
 * 자체 임베딩 클라이언트 (step06, = Spring 의 OpenAiCompatibleEmbeddingClient).
 *
 * Ollama, vLLM, TEI 모두 OpenAI 호환 `POST {baseUrl}/embeddings` 를 제공한다:
 *   요청 {"model": "bge-m3", "input": ["문장1", "문장2", ...]}  →  응답 {"data": [{"index": 0, "embedding": [...]}, ...]}
 *
 * 타임아웃은 LLM 클라이언트와 같은 방식 (undici Agent, 내장 fetch 의 300초 고정 함정 피하기):
 *   - connect.timeout 5s        : 서버가 꺼져 있거나 주소가 틀리면 빨리 실패
 *   - headersTimeout/bodyTimeout: 응답 대기 (기본 120s). 부하가 크면 조각 17개 임베딩도 수십 초 걸린다
 */
export class OpenAiCompatibleEmbeddingClient implements EmbeddingClient {
  readonly model: string;
  readonly dims: number;
  private readonly dispatcher: Agent;

  constructor(private readonly props: EmbeddingProps) {
    this.model = props.model;
    this.dims = props.dims;
    this.dispatcher = new Agent({
      connect: { timeout: 5_000 },
      headersTimeout: props.timeoutMs,
      bodyTimeout: props.timeoutMs,
    });
  }

  async embed(texts: string[]): Promise<number[][]> {
    if (texts.length === 0) return [];
    const started = Date.now();

    let body: EmbeddingResponse;
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (this.props.apiKey) headers.Authorization = `Bearer ${this.props.apiKey}`;
      const res = await fetch(`${this.props.baseUrl}/embeddings`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ model: this.model, input: texts }),
        dispatcher: this.dispatcher,
      });
      if (!res.ok) throw new EmbeddingServerError(res.status, await res.text().catch(() => ''));
      body = (await res.json()) as EmbeddingResponse;
    } catch (err) {
      throw this.translate(err);
    }

    const data = body.data ?? [];
    if (data.length !== texts.length) {
      throw new EmbeddingServerError(502, `임베딩 개수 불일치: 요청 ${texts.length}, 응답 ${data.length}`);
    }
    // OpenAI 규격상 index 가 있으면 그 순서로 (보통 이미 입력 순서)
    const vectors = [...data].sort((a, b) => (a.index ?? 0) - (b.index ?? 0)).map((d) => d.embedding ?? []);
    for (const v of vectors) {
      // 모델을 바꿨는데 테이블은 vector(1024) → INSERT 에서 터지기 전에, 원인이 보이는 메시지로 여기서 멈춘다
      if (v.length !== this.dims) throw new EmbeddingDimensionError(this.dims, v.length, this.model);
    }

    log.info(`embedding model=${this.model} count=${texts.length} dims=${this.dims} elapsedMs=${Date.now() - started}`);
    return vectors;
  }

  /** fetch 네트워크 오류(TypeError, 원인은 cause.code) → 503 용 에러. LLM 클라이언트의 translate 와 같은 규칙 */
  private translate(err: unknown): Error {
    if (err instanceof EmbeddingServerError) return err;
    if (err instanceof SyntaxError) return new EmbeddingServerError(502, `임베딩 응답이 JSON 이 아닙니다: ${err.message}`);
    if (err instanceof TypeError) {
      const cause = (err as { cause?: { code?: string; message?: string } }).cause;
      const code = cause?.code ?? cause?.message ?? err.message;
      if (code.includes('TIMEOUT')) {
        return new EmbeddingUnavailableError(`임베딩 응답 시간 초과 (${this.props.timeoutMs}ms, ${code}): ${this.props.baseUrl}`);
      }
      return new EmbeddingUnavailableError(`임베딩 서버 연결 실패: ${this.props.baseUrl} (${code})`);
    }
    return err instanceof Error ? err : new Error(String(err));
  }
}

interface EmbeddingResponse {
  data?: { index?: number; embedding?: number[] }[];
}
