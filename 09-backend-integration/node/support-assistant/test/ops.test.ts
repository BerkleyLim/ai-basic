import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import express from 'express';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LlmUnavailableError } from '../src/ai/errors';
import type { LlmClient } from '../src/ai/llmClient';
import { assistantRouter } from '../src/assistant/assistantRouter';
import { AssistantService } from '../src/assistant/assistantService';
import type { ClassificationService } from '../src/assistant/classify/classificationService';
import { RULES } from '../src/assistant/guard/guardrails';
import { errorHandler } from '../src/common/errorHandler';
import { NotFoundError } from '../src/common/errors';
import { HealthChecker, hasModel, judge } from '../src/ops/health';
import { ALL_OUTCOMES, createMetrics, outcomeOf } from '../src/ops/metrics';
import { opsRouter } from '../src/ops/opsRouter';
import type { OrderService } from '../src/order/orderService';
import { SearchUnavailableError, type SearchHit, type Searcher } from '../src/rag/retriever';
import type { Ticket } from '../src/ticket/ticket';
import type { TicketService } from '../src/ticket/ticketService';

/**
 * step09 운영: 지표(라벨 0 초기화, outcome 별 증가), 헬스체크(가짜 모델 서버), 구조화 로그(본문·PII 없음).
 * LLM·DB 없이 가짜로. 진짜 Express 앱에 띄워서 GET /metrics 텍스트를 그대로 확인한다.
 */
const SECRET_CONTENT = '제 번호 010-1234-5678 로 연락 주세요. 출고 전인데 주소를 바꾸고 싶어요.';
const ticket: Ticket = {
  id: 1,
  customerName: '평가',
  title: '주소 변경',
  content: SECRET_CONTENT,
  status: 'OPEN',
  answer: null,
  createdAt: new Date(),
};
const hit = (similarity: number): SearchHit => ({
  chunkId: 1,
  documentId: 1,
  title: '계정 및 보안',
  accessRole: 'agent',
  section: '3. 개인정보 변경',
  sourceUri: 'docs/account_security.md',
  content: '[계정 및 보안 > 3. 개인정보 변경]\n마이페이지에서 바꿀 수 있습니다.',
  score: 0.016,
  similarity,
});

type Mode = 'ok' | 'no_doc' | 'violation' | 'search_down' | 'llm_down';
const servers: Server[] = [];

async function listen(server: Server): Promise<string> {
  servers.push(server);
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', () => r()));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}

afterEach(async () => {
  vi.restoreAllMocks();
  await Promise.all(servers.splice(0).map((s) => new Promise<void>((r) => { s.close(() => r()); s.closeAllConnections(); })));
});

/** 진짜 라우터 + 가짜 의존성. mode 를 바꿔 가며 같은 앱(같은 레지스트리)에 요청 */
async function startApp() {
  const state: { mode: Mode } = { mode: 'ok' };
  const searcher: Searcher = {
    hybridSearch: async () => {
      if (state.mode === 'search_down') throw new SearchUnavailableError('검색 실패: connect ECONNREFUSED');
      return [hit(state.mode === 'no_doc' ? 0.3 : 0.7)];
    },
    bestSimilarity: async () => 0,
  };
  const ticketService = {
    get: async (id: number) => {
      if (id !== 1) throw new NotFoundError(`문의를 찾을 수 없습니다: ${id}`);
      return ticket;
    },
  } as unknown as TicketService;
  const orderService = { findByCustomer: async () => [] } as unknown as OrderService;
  const llm: LlmClient = {
    generate: async () => {
      if (state.mode === 'llm_down') throw new LlmUnavailableError('LLM 서버 연결 실패');
      const text = state.mode === 'violation' ? '[회사명] 입니다. 주소 변경 접수가 완료되었습니다.' : '마이페이지에서 바꿔 주세요.';
      return { text, model: 'fake-7b', inputTokens: 100, outputTokens: 20, finishReason: 'STOP' };
    },
  };
  const metrics = createMetrics();
  const svc = new AssistantService(ticketService, orderService, llm, searcher, () => '2026-12-03', { minSimilarity: 0.55, leakMarkers: [] }, metrics);
  const app = express();
  app.use(express.json());
  app.use(opsRouter(metrics));
  app.use('/assistant', assistantRouter(svc, {} as ClassificationService));
  app.use(errorHandler);
  const base = await listen(createServer(app));
  const metricsText = async () => (await fetch(`${base}/metrics`)).text();
  const draft = (id: number | string = 1) => fetch(`${base}/assistant/tickets/${id}/draft`, { method: 'POST' });
  return { state, base, metricsText, draft };
}

/** /metrics 텍스트에서 시계열 하나의 값 */
function value(text: string, series: string): number {
  const line = text.split('\n').find((l) => l.startsWith(`${series} `));
  if (!line) throw new Error(`시계열 없음: ${series}`);
  return Number(line.slice(series.length + 1));
}

describe('지표 (step09)', () => {
  it('기동 직후: outcome 5개·rule 6개·kind 2개가 0 으로 이미 있다 (첫 장애도 increase 로 잡히게)', async () => {
    const { metricsText } = await startApp();
    const text = await metricsText();
    expect(text).toContain('llm_requests_total{outcome="search_error"} 0');
    for (const o of ALL_OUTCOMES) expect(value(text, `llm_requests_total{outcome="${o}"}`)).toBe(0);
    for (const r of RULES) expect(value(text, `guardrail_violations_total{rule="${r}"}`)).toBe(0);
    expect(value(text, 'llm_tokens_total{kind="input"}')).toBe(0);
    expect(value(text, 'llm_tokens_total{kind="output"}')).toBe(0);
    expect(text).not.toContain('mcp_error');
    // 08 과 같은 버킷 (le 는 prom-client 표기 그대로)
    for (const le of ['0.5', '1', '2', '5', '10', '20', '30', '60', '120', '300', '+Inf']) {
      expect(text).toContain(`llm_ttft_seconds_bucket{le="${le}"} 0`);
    }
    expect(text).toContain('support_step_seconds_bucket{le="0.5",step="search"} 0');
  });

  it('ok → ok +1, 토큰·TTFT·단계 시간 기록', async () => {
    const { metricsText, draft } = await startApp();
    expect((await draft()).status).toBe(200);
    const text = await metricsText();
    expect(value(text, 'llm_requests_total{outcome="ok"}')).toBe(1);
    expect(value(text, 'llm_tokens_total{kind="input"}')).toBe(100);
    expect(value(text, 'llm_tokens_total{kind="output"}')).toBe(20);
    expect(value(text, 'llm_ttft_seconds_count')).toBe(1);
    expect(value(text, 'llm_request_seconds_count')).toBe(1);
    for (const step of ['order', 'search', 'llm']) expect(value(text, `support_step_seconds_count{step="${step}"}`)).toBe(1);
  });

  it('no_doc (문턱 미만) · needs_review (위반 → rule 카운터) · search_error · llm_error 각각 +1', async () => {
    const { state, metricsText, draft } = await startApp();
    state.mode = 'no_doc';
    expect((await draft()).status).toBe(200);
    state.mode = 'violation';
    expect((await draft()).status).toBe(200);
    state.mode = 'search_down';
    expect((await draft()).status).toBe(503);
    state.mode = 'llm_down';
    expect((await draft()).status).toBe(503);

    const text = await metricsText();
    expect(value(text, 'llm_requests_total{outcome="no_doc"}')).toBe(1);
    expect(value(text, 'llm_requests_total{outcome="needs_review"}')).toBe(1);
    expect(value(text, 'llm_requests_total{outcome="search_error"}')).toBe(1);
    expect(value(text, 'llm_requests_total{outcome="llm_error"}')).toBe(1);
    expect(value(text, 'llm_requests_total{outcome="ok"}')).toBe(0);
    expect(value(text, 'guardrail_violations_total{rule="placeholder"}')).toBe(1);
    expect(value(text, 'guardrail_violations_total{rule="claimed_action"}')).toBe(1);
    expect(value(text, 'guardrail_violations_total{rule="password_request"}')).toBe(0);
    expect(value(text, 'llm_request_seconds_count')).toBe(4);
    expect(value(text, 'llm_ttft_seconds_count')).toBe(1); // LLM 을 실제로 받은 건 violation 한 번뿐
  });

  it('문의 없음(404)·잘못된 id(400) 는 사용자 오류 → llm_requests 에 안 들어간다', async () => {
    const { metricsText, draft } = await startApp();
    expect((await draft(999)).status).toBe(404);
    expect((await draft('abc')).status).toBe(400);
    const text = await metricsText();
    for (const o of ALL_OUTCOMES) expect(value(text, `llm_requests_total{outcome="${o}"}`)).toBe(0);
    expect(value(text, 'llm_request_seconds_count')).toBe(0);
  });

  it('스트리밍도 같은 지표에 기록 (TTFT 포함)', async () => {
    const { base, metricsText } = await startApp();
    const body = await (await fetch(`${base}/assistant/tickets/1/draft/stream`, { method: 'POST' })).text();
    expect(body).toContain('event: done');
    const text = await metricsText();
    expect(value(text, 'llm_requests_total{outcome="ok"}')).toBe(1);
    expect(value(text, 'llm_ttft_seconds_count')).toBe(1);
  });

  it('앱마다 레지스트리가 따로 → 앞 앱의 숫자가 이어지지 않는다', async () => {
    const first = await startApp();
    await first.draft();
    const second = await startApp();
    expect(value(await second.metricsText(), 'llm_requests_total{outcome="ok"}')).toBe(0);
  });

  it('outcomeOf: 결과·예외 → 라벨, 사용자 오류·모르는 예외는 null', () => {
    expect(outcomeOf({ model: '', needsReview: false })).toBe('no_doc');
    expect(outcomeOf({ model: 'm', needsReview: true })).toBe('needs_review');
    expect(outcomeOf({ model: 'm', needsReview: false })).toBe('ok');
    expect(outcomeOf(new SearchUnavailableError('x'))).toBe('search_error');
    expect(outcomeOf(new LlmUnavailableError('x'))).toBe('llm_error');
    expect(outcomeOf(new NotFoundError('x'))).toBeNull();
    expect(outcomeOf(new Error('x'))).toBeNull();
  });
});

describe('구조화 로그 (step09)', () => {
  it('요청마다 JSON 한 줄: 숫자·라벨만, 문의 본문·초안·전화번호 없음. 장애는 stage + 원인 클래스명', async () => {
    const out: string[] = [];
    vi.spyOn(console, 'log').mockImplementation((s: string) => void out.push(s));
    vi.spyOn(console, 'warn').mockImplementation((s: string) => void out.push(s));
    vi.spyOn(console, 'error').mockImplementation((s: string) => void out.push(s));
    const { state, draft } = await startApp();
    await draft();
    state.mode = 'search_down';
    await draft();

    const events = out.filter((l) => l.includes('"event":"draft"')).map((l) => JSON.parse(l) as Record<string, unknown>);
    expect(events).toHaveLength(2);
    expect(events[0]).toMatchObject({ ticket: 1, outcome: 'ok', model: 'fake-7b', inputTokens: 100, outputTokens: 20, needsReview: false, violations: [] });
    expect(Object.keys(events[0]!.steps as object)).toEqual(['order', 'search', 'llm']);
    expect(typeof events[0]!.ttft).toBe('number');
    expect(events[1]).toMatchObject({ outcome: 'search_error', stage: 'search', error: 'SearchUnavailableError', level: 'ERROR' });

    const all = events.map((e) => JSON.stringify(e)).join('\n');
    expect(all).not.toContain('010-1234-5678');
    expect(all).not.toContain('주소를 바꾸고');
    expect(all).not.toContain('마이페이지에서 바꿔');
  });
});

/** 가짜 OpenAI 호환 /v1/models 서버 */
async function fakeModels(ids: string[]): Promise<string> {
  const server = createServer((req, res) => {
    if (req.url === '/v1/models') {
      res.setHeader('Content-Type', 'application/json');
      res.end(JSON.stringify({ object: 'list', data: ids.map((id) => ({ id, object: 'model' })) }));
    } else {
      res.statusCode = 404;
      res.end();
    }
  });
  return `${await listen(server)}/v1`;
}

/** 닫힌 포트 (열었다 바로 닫는다. 포트 1 같은 특수 포트는 쓰지 않는다) */
async function closedPort(): Promise<string> {
  const s = createServer();
  await new Promise<void>((r) => s.listen(0, '127.0.0.1', () => r()));
  const port = (s.address() as AddressInfo).port;
  await new Promise<void>((r) => s.close(() => r()));
  return `http://127.0.0.1:${port}/v1`;
}

const fakePool = (chunks: number | Error) => ({
  query: async () => {
    if (chunks instanceof Error) throw chunks;
    return { rows: [{ n: chunks }] };
  },
});

async function opsApp(health: HealthChecker): Promise<string> {
  const app = express();
  app.use(opsRouter(createMetrics(), health));
  return listen(createServer(app));
}

describe('헬스체크 (step09)', () => {
  it('모델이 다 있고 DB 에 조각이 있으면 UP 200 (Ollama 의 ":latest" 태그도 같은 모델로 본다)', async () => {
    const url = await fakeModels(['qwen2.5:7b', 'bge-m3:latest']);
    const health = new HealthChecker({
      pool: fakePool(17) as never,
      llm: { baseUrl: url, model: 'qwen2.5:7b' },
      embedding: { baseUrl: url, model: 'bge-m3' },
    });
    const base = await opsApp(health);
    for (const path of ['/health/ready', '/health']) {
      const res = await fetch(base + path);
      expect(res.status).toBe(200);
      expect(await res.json()).toEqual({
        status: 'UP',
        checks: { db: 'ok (chunks=17)', llm: 'ok (qwen2.5:7b)', embedding: 'ok (bge-m3)' },
        degraded: [],
      });
    }
  });

  it('LLM 모델이 목록에 없으면 "model not loaded" — 200 UP + degraded (step10: llm 은 트래픽을 빼지 않는다), 조각 0 도 UP 경고', async () => {
    const url = await fakeModels(['bge-m3:latest']);
    const health = new HealthChecker({
      pool: fakePool(0) as never,
      llm: { baseUrl: url, model: 'qwen2.5:7b' },
      embedding: { baseUrl: url, model: 'bge-m3' },
    });
    const res = await fetch(`${await opsApp(health)}/health/ready`);
    expect(res.status).toBe(200);
    const body = (await res.json()) as { status: string; checks: Record<string, string>; degraded: string[] };
    expect(body.status).toBe('UP');
    expect(body.degraded).toEqual(['llm']);
    expect(body.checks.llm).toBe('down: model not loaded (qwen2.5:7b)');
    expect(body.checks.db).toMatch(/^ok \(chunks=0/);
    expect(body.checks.embedding).toBe('ok (bge-m3)');
  });

  it('임베딩 서버 연결 거부 + DB 오류 → DOWN 503, liveness 는 그래도 200', async () => {
    const url = await fakeModels(['qwen2.5:7b']);
    const health = new HealthChecker({
      pool: fakePool(Object.assign(new Error('connect ECONNREFUSED'), { code: 'ECONNREFUSED' })) as never,
      llm: { baseUrl: url, model: 'qwen2.5:7b' },
      embedding: { baseUrl: await closedPort(), model: 'bge-m3' },
    });
    const base = await opsApp(health);
    const ready = await fetch(`${base}/health/ready`);
    expect(ready.status).toBe(503);
    expect(await ready.json()).toEqual({
      status: 'DOWN',
      checks: { db: 'down: ECONNREFUSED', llm: 'ok (qwen2.5:7b)', embedding: 'down: ECONNREFUSED' },
      degraded: ['embedding'],
    });
    const live = await fetch(`${base}/health/live`);
    expect(live.status).toBe(200);
    expect(await live.json()).toEqual({ status: 'UP' });
  });

  it('응답이 늦으면 타임아웃으로 down (오래 매달리지 않는다) — llm 이라 UP + degraded', async () => {
    const slow = await listen(createServer(() => undefined)); // 응답을 안 준다
    const url = await fakeModels(['qwen2.5:7b', 'bge-m3']);
    const health = new HealthChecker({
      pool: fakePool(3) as never,
      llm: { baseUrl: `${slow}/v1`, model: 'qwen2.5:7b' },
      embedding: { baseUrl: url, model: 'bge-m3' },
      timeoutMs: 200,
    });
    const started = Date.now();
    const report = await health.readiness();
    expect(Date.now() - started).toBeLessThan(2_000);
    expect(report.checks.llm).toBe('down: timeout');
    expect(report.status).toBe('UP');
    // 정상 가짜 서버(임베딩)도 부하가 크면 200ms 를 넘길 수 있다 (실측) → llm 이 들어 있는지만 본다
    expect(report.degraded).toContain('llm');
  });

  it('judge: db 만 DOWN 을 만든다, 나머지 down 은 degraded (step10)', () => {
    expect(judge({ db: 'ok (chunks=1)', llm: 'down: timeout', embedding: 'down: ECONNREFUSED' })).toEqual({
      status: 'UP',
      checks: { db: 'ok (chunks=1)', llm: 'down: timeout', embedding: 'down: ECONNREFUSED' },
      degraded: ['llm', 'embedding'],
    });
    expect(judge({ db: 'down: ECONNREFUSED', llm: 'ok (m)' }).status).toBe('DOWN');
    expect(judge({ llm: 'ok (m)' }).status).toBe('DOWN'); // db 검사 결과가 없으면 not ready
  });

  it('hasModel: 정확히 같거나 ":latest" 만 붙은 것', () => {
    expect(hasModel(['bge-m3:latest'], 'bge-m3')).toBe(true);
    expect(hasModel(['qwen2.5:7b'], 'qwen2.5:7b')).toBe(true);
    expect(hasModel(['qwen2.5:14b'], 'qwen2.5:7b')).toBe(false);
    expect(hasModel([], 'bge-m3')).toBe(false);
  });
});
