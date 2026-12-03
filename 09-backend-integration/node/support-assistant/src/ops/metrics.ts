import { collectDefaultMetrics, Counter, Histogram, Registry } from 'prom-client';
import { AiResponseError } from '../common/errors';
import { LlmServerError, LlmUnavailableError } from '../ai/errors';
import { RULES } from '../assistant/guard/guardrails';
import { SearchUnavailableError } from '../rag/retriever';

/**
 * step09 운영 지표 (Prometheus 형식, prom-client).
 *
 * 이름·라벨·버킷은 08-integration/service/support_service.py 와 **글자까지 같다**
 * → 07-llmops/monitoring/alerts.yml 알림 규칙과 대시보드를 이 앱에 그대로 붙일 수 있다.
 *
 * Spring 비유: Micrometer MeterRegistry 에 Counter·Timer 를 등록하는 @Configuration.
 * prom-client 는 기본으로 **전역 레지스트리** 하나에 등록한다 (= static 싱글턴). 그러면 테스트에서 앱을 여러 번 만들 때
 * "같은 이름 지표가 이미 있음" 오류가 나거나 숫자가 앞 테스트에서 이어진다 → 앱마다 `new Registry()` 를 따로 만든다.
 */

/** 초안 요청 결과 라벨. 08 의 mcp_error 는 뺐다 (이 앱은 MCP 를 **제공**만 하고 초안 흐름에서 부르지 않는다) */
export const ALL_OUTCOMES = ['ok', 'no_doc', 'needs_review', 'search_error', 'llm_error'] as const;
export type Outcome = (typeof ALL_OUTCOMES)[number];

/** 단계 라벨: order = 문의·주문 조회 + orderFacts, search = 검색 + 관련성, llm = 생성 */
export const STEPS = ['order', 'search', 'llm'] as const;
export type Step = (typeof STEPS)[number];

/** 08 BUCKETS (초). 자체 LLM 은 수 초~수십 초라 기본 버킷(0.005~10초)으로는 다 맨 끝 칸에 몰린다 */
export const BUCKETS = [0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300];

/**
 * 초안 결과(또는 예외) → outcome 라벨. null = **세지 않는다** (서비스 장애가 아님).
 *   - 응답: model 이 '' 이면 LLM 을 안 부른 것 (근거 0건·문턱 미만, step07·08) → no_doc. 아니면 needsReview 로 ok / needs_review
 *   - SearchUnavailableError → search_error (임베딩 서버·검색 SQL)
 *   - LlmUnavailableError(503) · LlmServerError(502) · AiResponseError(422: 거절·잘림) → llm_error
 *   - 그 밖 (NotFoundError 404, BadRequestError 400, 클라이언트가 끊음, 모르는 예외) → null
 *     404·400 은 사용자 오류다. 장애 알림(오류율)에 섞으면 잘못된 id 를 많이 넣는 사람 때문에 알림이 울린다.
 */
export function outcomeOf(resultOrError: { model: string; needsReview: boolean } | unknown): Outcome | null {
  if (resultOrError instanceof SearchUnavailableError) return 'search_error';
  if (resultOrError instanceof LlmUnavailableError || resultOrError instanceof LlmServerError || resultOrError instanceof AiResponseError) {
    return 'llm_error';
  }
  if (resultOrError instanceof Error || typeof resultOrError !== 'object' || resultOrError === null) return null;
  if (!('model' in resultOrError) || !('needsReview' in resultOrError)) return null;
  if (resultOrError.model === '') return 'no_doc';
  return resultOrError.needsReview ? 'needs_review' : 'ok';
}

export interface Metrics {
  registry: Registry;
  requests: Counter<'outcome'>;
  stepSeconds: Histogram<'step'>;
  ttftSeconds: Histogram;
  requestSeconds: Histogram;
  tokens: Counter<'kind'>;
  violations: Counter<'rule'>;
}

/**
 * 레지스트리 하나 + 지표 6개. **라벨을 0 으로 미리 만든다** (DESIGN 6):
 * 라벨 값은 처음 inc() 할 때 생긴다 → 첫 search_error 때 시계열이 "없음 → 1" 이 되고,
 * increase() 는 없던 시계열의 첫 값을 증가로 보지 않아 **첫 장애에 알림이 안 울린다** (07 카오스 훈련에서 실제로 겪음).
 *
 * defaultMetrics: Node 프로세스 기본 지표 (메모리, 이벤트 루프 지연, GC) — 운영 앱(server.ts)에서만 켠다.
 */
export function createMetrics(opts: { defaultMetrics?: boolean } = {}): Metrics {
  const registry = new Registry();
  if (opts.defaultMetrics) collectDefaultMetrics({ register: registry });
  const registers = [registry];

  const requests = new Counter({ name: 'llm_requests_total', help: '초안 요청 결과', labelNames: ['outcome'] as const, registers });
  const stepSeconds = new Histogram({ name: 'support_step_seconds', help: '단계별 시간', labelNames: ['step'] as const, buckets: BUCKETS, registers });
  const ttftSeconds = new Histogram({ name: 'llm_ttft_seconds', help: 'LLM 첫 토큰까지 시간', buckets: BUCKETS, registers });
  const requestSeconds = new Histogram({ name: 'llm_request_seconds', help: '초안 요청 전체 시간', buckets: BUCKETS, registers });
  const tokens = new Counter({ name: 'llm_tokens_total', help: '토큰 수', labelNames: ['kind'] as const, registers });
  const violations = new Counter({ name: 'guardrail_violations_total', help: '출력 가드레일 위반', labelNames: ['rule'] as const, registers });

  // 라벨 0 초기화 (prom-client: labels(...) 만 부르면 값이 안 생긴다 → inc(0) 으로 0 을 만든다)
  for (const outcome of ALL_OUTCOMES) requests.labels(outcome).inc(0);
  for (const kind of ['input', 'output']) tokens.labels(kind).inc(0);
  for (const rule of RULES) violations.labels(rule).inc(0);
  for (const step of STEPS) stepSeconds.zero({ step });

  return { registry, requests, stepSeconds, ttftSeconds, requestSeconds, tokens, violations };
}
