import type pg from 'pg';

/**
 * step09 헬스체크 (= Spring Actuator HealthIndicator 묶음 + readiness 그룹).
 *
 * readiness: 의존성을 **실제로** 찔러 본다 (짧은 타임아웃, 병렬).
 *   step10 에서 바꾼 판단: 503(DOWN) 은 **db 만** 만든다. llm·embedding 이 down 이면 200 UP + degraded: ['llm', ...]
 *   - 부하 때 LLM 목록 조회가 3초를 넘어 ready 503 이 났는데 앱은 초안을 정상으로 만들고 있었다 (step10 실측)
 *   - LLM 은 모든 인스턴스가 같이 쓴다 → LLM 다운 = 모든 인스턴스 not ready = 로드밸런서가 전부 빼서
 *     AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유)
 *   - 초안은 어차피 요청마다 503 + stage 로 실패하고, LLM 장애 알림은 지표(llm_error)와 degraded 로 본다
 *   - llm      : GET {LLM base-url}/models → 설정한 모델이 목록에 있나 (없으면 "model not loaded")
 *   - embedding: 같은 방식으로 임베딩 모델
 *   - db       : SELECT count(*) FROM support_node.document_chunk
 *                0 이면 DOWN 이 아니라 UP + "chunks=0" (문서 미등록 = 기능 저하. 초안은 no_doc 로 응답하고, 앱을 내려도 안 고쳐진다)
 * liveness: 프로세스가 살아서 요청을 받는지만. 의존성을 보지 않는다 → routes 쪽 (항상 200)
 */
export type CheckStatus = 'UP' | 'DOWN';

export interface HealthReport {
  status: CheckStatus;
  checks: Record<string, string>;
  /** down 이지만 트래픽은 계속 받는 의존성 (llm, embedding). 비어 있으면 모두 정상 */
  degraded: string[];
}

/** 이 검사가 down 이면 not ready (트래픽을 뺀다). 나머지는 degraded 로만 */
export const REQUIRED_CHECKS = ['db'];

/** checks → 판정 (순수 함수) */
export function judge(checks: Record<string, string>): HealthReport {
  const isDown = (v: string | undefined) => v === undefined || v.startsWith(DOWN);
  const status: CheckStatus = REQUIRED_CHECKS.some((k) => isDown(checks[k])) ? 'DOWN' : 'UP';
  const degraded = Object.keys(checks).filter((k) => !REQUIRED_CHECKS.includes(k) && isDown(checks[k]));
  return { status, checks, degraded };
}

export interface ModelEndpoint {
  baseUrl: string;
  model: string;
  apiKey?: string;
}

export interface HealthTargets {
  pool: Pick<pg.Pool, 'query'>;
  llm: ModelEndpoint;
  embedding: ModelEndpoint;
  /** 검사 하나의 최대 시간 (기본 3초). 헬스체크가 느리면 오케스트레이터가 타임아웃으로 DOWN 처리한다 */
  timeoutMs?: number;
}

const DOWN = 'down';

/**
 * Ollama 의 /v1/models 는 태그를 붙여 준다 ("bge-m3" → "bge-m3:latest"). vLLM 은 --served-model-name 그대로.
 * 그래서 설정값과 같거나, 설정값 + ":latest" 이면 있는 것으로 본다.
 */
export function hasModel(ids: string[], model: string): boolean {
  return ids.some((id) => id === model || id === `${model}:latest`);
}

async function checkModel(target: ModelEndpoint, timeoutMs: number): Promise<string> {
  const url = `${target.baseUrl.replace(/\/+$/, '')}/models`;
  const res = await fetch(url, {
    headers: target.apiKey ? { Authorization: `Bearer ${target.apiKey}` } : {},
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const body = (await res.json()) as { data?: { id?: string }[] };
  const ids = (body.data ?? []).flatMap((m) => (typeof m.id === 'string' ? [m.id] : []));
  if (!hasModel(ids, target.model)) throw new Error(`model not loaded (${target.model})`);
  return `ok (${target.model})`;
}

async function checkDb(pool: HealthTargets['pool'], timeoutMs: number): Promise<string> {
  const query = pool.query<{ n: number }>('SELECT count(*)::int AS n FROM support_node.document_chunk');
  const timeout = new Promise<never>((_, reject) => {
    setTimeout(() => reject(new Error(`timeout ${timeoutMs}ms`)), timeoutMs).unref();
  });
  const { rows } = await Promise.race([query, timeout]);
  const n = rows[0]?.n ?? 0;
  return n === 0 ? 'ok (chunks=0, 문서 미등록: POST /documents/sample)' : `ok (chunks=${n})`;
}

/** 실패 사유를 짧게: "down: model not loaded (x)" / "down: ECONNREFUSED" / "down: TimeoutError" */
function reason(err: unknown): string {
  if (!(err instanceof Error)) return `${DOWN}: ${String(err)}`;
  // AbortSignal.timeout → DOMException TimeoutError (code 가 숫자 23 이라 code 보다 먼저 본다)
  if (err.name === 'TimeoutError' || err.name === 'AbortError') return `${DOWN}: timeout`;
  const cause = (err as { cause?: { code?: unknown } }).cause;
  if (typeof cause?.code === 'string') return `${DOWN}: ${cause.code}`; // fetch 연결 거부 → TypeError('fetch failed') + cause.code
  const code = (err as { code?: unknown }).code;
  if (typeof code === 'string') return `${DOWN}: ${code}`; // pg 연결 거부 ECONNREFUSED, 스키마 없음 42P01 등
  return `${DOWN}: ${err.message}`;
}

export class HealthChecker {
  constructor(private readonly targets: HealthTargets) {}

  async readiness(): Promise<HealthReport> {
    const timeoutMs = this.targets.timeoutMs ?? 3_000;
    const entries: [string, Promise<string>][] = [
      ['db', checkDb(this.targets.pool, timeoutMs)],
      ['llm', checkModel(this.targets.llm, timeoutMs)],
      ['embedding', checkModel(this.targets.embedding, timeoutMs)],
    ];
    const settled = await Promise.allSettled(entries.map(([, p]) => p)); // 병렬: 가장 느린 것 하나만큼만 걸린다
    const checks: Record<string, string> = {};
    entries.forEach(([name], i) => {
      const r = settled[i]!;
      checks[name] = r.status === 'fulfilled' ? r.value : reason(r.reason);
    });
    return judge(checks);
  }
}
