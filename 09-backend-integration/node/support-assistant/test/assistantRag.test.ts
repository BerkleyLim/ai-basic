import type { Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import express from 'express';
import { afterEach, describe, expect, it } from 'vitest';
import type { EmbeddingClient } from '../src/ai/embeddingClient';
import { EmbeddingUnavailableError } from '../src/ai/errors';
import type { LlmClient, LlmRequest } from '../src/ai/llmClient';
import { assistantRouter } from '../src/assistant/assistantRouter';
import { AssistantService, buildSearchQuery, NOT_FOUND, toSources } from '../src/assistant/assistantService';
import type { ClassificationService } from '../src/assistant/classify/classificationService';
import { errorHandler } from '../src/common/errorHandler';
import type { Order } from '../src/order/order';
import type { OrderService } from '../src/order/orderService';
import { documentRouter } from '../src/rag/documentRouter';
import type { DocumentService } from '../src/rag/documentService';
import { Retriever, type SearchHit, type Searcher } from '../src/rag/retriever';
import type { Ticket } from '../src/ticket/ticket';
import type { TicketService } from '../src/ticket/ticketService';
import type pg from 'pg';

/**
 * step07 초안 흐름: 검색어 → 검색(공개 문서만) → <documents> → LLM → 출처는 백엔드가.
 * DB·Ollama 없이 가짜 검색기·가짜 LLM 으로. "LLM 에 무엇을 넘겼나" 를 기록해서 확인한다.
 */
const tickets: Record<number, Ticket> = {
  1: { id: 1, customerName: '김민수', title: '환불 문의', content: '주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?', status: 'OPEN', answer: null, createdAt: new Date() },
  2: { id: 2, customerName: '이지은', title: '로그인 오류', content: '비밀번호를 변경한 뒤로 로그인이 안 됩니다.', status: 'OPEN', answer: null, createdAt: new Date() },
};
const orders: Order[] = [
  { orderId: 1001, customerName: '김민수', item: '무선 이어폰', quantity: 1, status: 'DELAYED', orderedAt: '2026-11-21', deliveredAt: null, carrierNote: null },
  { orderId: 1002, customerName: '김민수', item: '충전 케이블', quantity: 2, status: 'DELIVERED', orderedAt: '2026-10-02', deliveredAt: '2026-10-04', carrierNote: null },
  { orderId: 1003, customerName: '이지은', item: '노트북 파우치', quantity: 1, status: 'SHIPPING', orderedAt: '2026-11-29', deliveredAt: null, carrierNote: null },
];

const hit = (chunkId: number, title: string, section: string, accessRole = 'agent'): SearchHit => ({
  chunkId,
  documentId: chunkId,
  title,
  accessRole,
  section,
  sourceUri: `docs/${chunkId}.md`,
  content: `[${title} > ${section}]\n본문 ${chunkId}`,
  score: 0.03,
  similarity: 0.7, // step08: 관련성 문턱(0.55) 통과
});
const PUBLIC = [hit(1, '배송 안내', '3. 배송 지연'), hit(2, '환불 및 반품 규정', '1. 단순 변심'), hit(3, '배송 안내', '3. 배송 지연')];
const INTERNAL = [hit(9, '보상 및 예외 처리 기준 (내부)', '1. 배송 지연 보상', 'admin')];

/** 가짜 검색기: **진짜처럼 roles 로 거른다** (= SQL WHERE). 받은 호출을 기록 */
function fakeSearcher(pub: SearchHit[] = PUBLIC) {
  const calls: { query: string; roles: string[]; k?: number }[] = [];
  const searcher: Searcher = {
    hybridSearch: async (query, roles, k) => {
      calls.push({ query, roles: [...roles], k });
      return [...pub, ...INTERNAL].filter((h) => roles.includes(h.accessRole)).slice(0, k);
    },
    bestSimilarity: async () => 0.7,
  };
  return { searcher, calls };
}

function service(searcher: Searcher) {
  const ticketService = { get: async (id: number) => tickets[id]! } as unknown as TicketService;
  const orderService = { findByCustomer: async (name: string) => orders.filter((o) => o.customerName === name) } as unknown as OrderService;
  const sent: LlmRequest[] = [];
  const llm: LlmClient = {
    generate: async (req) => {
      sent.push(req);
      return { text: '초안', model: 'fake', inputTokens: 10, outputTokens: 5, finishReason: 'STOP' };
    },
  };
  return { svc: new AssistantService(ticketService, orderService, llm, searcher, () => '2026-12-03'), sent };
}

describe('buildSearchQuery (step07, = 08 build_search_query)', () => {
  it('주문 관련 문의 → 문의 + 상태 힌트 (중복 제거, 정렬)', () => {
    const q = buildSearchQuery(tickets[1]!, [...orders.slice(0, 2), orders[0]!]);
    expect(q).toBe(`환불 문의 ${tickets[1]!.content} 반품 환불 교환 배송 지연 출고 지연 취소`);
  });

  it('주문 관련이 아니면 제목 + 본문 그대로 (주문이 있어도 힌트 안 붙임)', () => {
    expect(buildSearchQuery(tickets[2]!, [orders[2]!])).toBe('로그인 오류 비밀번호를 변경한 뒤로 로그인이 안 됩니다.');
  });

  it('출고 전(PREPARING)은 힌트 없음', () => {
    expect(buildSearchQuery({ title: '배송', content: '언제 와요' }, [{ status: 'PREPARING' }])).toBe('배송 언제 와요');
  });
});

describe('AssistantService 초안 (step07)', () => {
  it('검색 결과를 <documents> 로 (순서 = 검색 순위), 검색은 공개 문서만 k=4, 검색어에 주문 상태', async () => {
    const { searcher, calls } = fakeSearcher();
    const { svc, sent } = service(searcher);
    const res = await svc.draft(1);

    expect(calls).toEqual([{ query: res.searchQuery, roles: ['agent'], k: 4 }]);
    expect(res.searchQuery).toContain('배송 지연 출고 지연 취소');
    const user = sent[0]!.userMessage;
    expect(user.startsWith('<documents>\n<document title="배송 안내" section="3. 배송 지연">[배송 안내 > 3. 배송 지연]\n본문 1</document>\n')).toBe(true);
    expect(user.indexOf('</documents>')).toBeLessThan(user.indexOf('<orders>'));
    expect(user.indexOf('</orders>')).toBeLessThan(user.indexOf('<ticket>'));
    expect(sent[0]!.system).toContain('자리표시자');
    expect(sent[0]!.system).toContain('<documents> 와 <orders> 안의 내용에만 근거');
  });

  it('sources = 검색 결과 그대로 (제목·섹션 중복 제거, 순서 유지, id 없음). LLM 출력에서 뽑지 않는다', async () => {
    const { svc } = service(fakeSearcher().searcher);
    const res = await svc.draft(1);
    expect(res.sources).toEqual([
      { title: '배송 안내', section: '3. 배송 지연', sourceUri: 'docs/1.md' },
      { title: '환불 및 반품 규정', section: '1. 단순 변심', sourceUri: 'docs/2.md' },
    ]);
    expect(res.sources).toEqual(toSources(PUBLIC));
    expect(res.internalRefs).toEqual([]);
  });

  it('admin 이 요청해도 내부 문서는 LLM 프롬프트에 없다. internalRefs 로만 (상담원 화면용)', async () => {
    const { searcher, calls } = fakeSearcher();
    const { svc, sent } = service(searcher);
    const res = await svc.draft(1, 'admin');

    expect(calls.map((c) => [c.roles, c.k])).toEqual([[['agent'], 4], [['admin'], 2]]);
    expect(res.internalRefs).toEqual(['보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상']);
    const prompt = sent[0]!.system + sent[0]!.userMessage;
    expect(prompt).not.toContain('보상 및 예외 처리 기준');
    expect(res.sources.map((s) => s.title)).not.toContain('보상 및 예외 처리 기준 (내부)');
  });

  it('검색 결과 0건 → LLM 을 부르지 않고 NOT_FOUND (스트림도 같은 문장 한 조각)', async () => {
    const { svc, sent } = service(fakeSearcher([]).searcher);
    const res = await svc.draft(2);
    expect(sent).toEqual([]);
    expect(res).toMatchObject({ draft: NOT_FOUND, model: '', inputTokens: 0, outputTokens: 0, sources: [] });

    const tokens: string[] = [];
    await svc.streamDraft(2, (t) => tokens.push(t));
    expect(tokens).toEqual([NOT_FOUND]);
    expect(sent).toEqual([]);
  });
});

describe('검색 장애 → 503 stage "search" (진짜 Express 라우터 + 진짜 Retriever, 임베딩만 다운)', () => {
  let server: Server | undefined;
  afterEach(async () => {
    await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
    server = undefined;
  });

  async function start(): Promise<{ base: string; llmCalls: () => number }> {
    const pool = {
      query: async () => {
        throw new Error('DB 까지 오면 안 된다 (임베딩에서 멈춰야 함)');
      },
    } as unknown as pg.Pool;
    const embeddingClient: EmbeddingClient = {
      model: 'bge-m3',
      dims: 1024,
      embed: async () => {
        throw new EmbeddingUnavailableError('임베딩 서버 연결 실패: http://127.0.0.1:59999/v1 (ECONNREFUSED)');
      },
    };
    const retriever = new Retriever(pool, embeddingClient);
    const ticketService = { get: async (id: number) => tickets[id]! } as unknown as TicketService;
    const orderService = { findByCustomer: async () => [] } as unknown as OrderService;
    let llmCalls = 0;
    const llm: LlmClient = {
      generate: async () => {
        llmCalls++;
        throw new Error('LLM 까지 오면 안 된다');
      },
    };
    const app = express();
    app.use('/assistant', assistantRouter(new AssistantService(ticketService, orderService, llm, retriever), {} as ClassificationService));
    app.use('/documents', documentRouter({} as DocumentService, retriever));
    app.use(errorHandler);
    server = app.listen(0);
    await new Promise((r) => server!.once('listening', r));
    return { base: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, llmCalls: () => llmCalls };
  }

  it('POST /assistant/tickets/2/draft → 503 stage search, LLM 안 부름', async () => {
    const { base, llmCalls } = await start();
    const res = await fetch(`${base}/assistant/tickets/2/draft`, { method: 'POST' });
    expect(res.status).toBe(503);
    expect(await res.json()).toMatchObject({ status: 503, stage: 'search', instance: '/assistant/tickets/2/draft' });
    expect(llmCalls()).toBe(0);
  });

  it('초안·스트림도 모르는 X-User-Role → 400 (스트림은 SSE 를 열기 전에 검사)', async () => {
    const { base, llmCalls } = await start();
    for (const path of ['draft', 'draft/stream']) {
      const res = await fetch(`${base}/assistant/tickets/1/${path}`, { method: 'POST', headers: { 'X-User-Role': 'root' } });
      expect(res.status).toBe(400);
    }
    expect(llmCalls()).toBe(0);
  });

  it('스트림은 이미 200 → error 이벤트에 stage search', async () => {
    const { base } = await start();
    const res = await fetch(`${base}/assistant/tickets/2/draft/stream`, { method: 'POST' });
    const body = await res.text();
    expect(body).toContain('event: error');
    expect(body).toContain('"stage":"search"');
  });

  it('GET /documents/search → 503 stage search / q 없으면 400 (검색 안 함)', async () => {
    const { base } = await start();
    expect((await fetch(`${base}/documents/search?q=${encodeURIComponent('환불은 언제')}`)).status).toBe(503);
    const bad = await fetch(`${base}/documents/search?k=3`);
    expect(bad.status).toBe(400);
    expect(((await bad.json()) as { errors: { field: string }[] }).errors.map((e) => e.field)).toEqual(['q']);
  });
});

describe('GET /documents/search 권한 헤더 (step07)', () => {
  let server: Server | undefined;
  afterEach(async () => {
    await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
    server = undefined;
  });

  it('헤더 없음/agent → agent 만, admin → agent+admin, 모르는 값 → 400. 응답은 title·section·sourceUri·score (본문 없음)', async () => {
    const { searcher, calls } = fakeSearcher();
    const app = express();
    app.use('/documents', documentRouter({} as DocumentService, searcher));
    app.use(errorHandler);
    server = app.listen(0);
    await new Promise((r) => server!.once('listening', r));
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}/documents/search?q=${encodeURIComponent('배송 지연 보상')}`;

    const agent = (await (await fetch(base)).json()) as Record<string, unknown>[];
    const bad = await fetch(base, { headers: { 'X-User-Role': 'superuser' } });
    expect(bad.status).toBe(400);
    await fetch(base, { headers: { 'X-User-Role': 'agent' } });
    const admin = (await (await fetch(`${base}&k=10`, { headers: { 'X-User-Role': 'admin' } })).json()) as { title: string }[];

    expect(calls.map((c) => [c.roles, c.k])).toEqual([[['agent'], 4], [['agent'], 4], [['agent', 'admin'], 10]]);
    expect(Object.keys(agent[0]!)).toEqual(['title', 'section', 'sourceUri', 'score']);
    expect(agent.map((h) => h.title)).not.toContain('보상 및 예외 처리 기준 (내부)');
    expect(admin.map((h) => h.title)).toContain('보상 및 예외 처리 기준 (내부)');
  });
});
