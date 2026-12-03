import { describe, expect, it } from 'vitest';
import type { LlmClient, LlmRequest } from '../src/ai/llmClient';
import { AssistantService, request } from '../src/assistant/assistantService';
import type { Order } from '../src/order/order';
import type { OrderService } from '../src/order/orderService';
import type { SearchHit, Searcher } from '../src/rag/retriever';
import type { Ticket } from '../src/ticket/ticket';
import type { TicketService } from '../src/ticket/ticketService';

/**
 * step04 워크플로: 주문 관련 문의만 주문을 조회하고, 사실을 <orders> 로 넘기는가. DB·LLM 없이 가짜 객체로.
 * (Spring 판에는 없는 테스트. Node 는 생성자에 가짜를 넣기 쉬워서 추가)
 * step07 부터는 검색기도 가짜 (늘 조각 1개) — 검색 쪽 확인은 assistantRag.test.ts
 */
const tickets: Record<number, Ticket> = {
  1: { id: 1, customerName: '김민수', title: '환불 문의', content: '주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?', status: 'OPEN', answer: null, createdAt: new Date() },
  2: { id: 2, customerName: '이지은', title: '로그인 오류', content: '비밀번호를 변경한 뒤로 로그인이 안 됩니다.', status: 'OPEN', answer: null, createdAt: new Date() },
};
const orders: Order[] = [
  { orderId: 1001, customerName: '김민수', item: '무선 이어폰', quantity: 1, status: 'DELAYED', orderedAt: '2026-11-21', deliveredAt: null, carrierNote: '물류센터 출고 지연' },
];

function service() {
  const calls: string[] = [];
  const ticketService = { get: async (id: number) => tickets[id]! } as unknown as TicketService;
  const orderService = {
    findByCustomer: async (name: string) => {
      calls.push(name);
      return orders.filter((o) => o.customerName === name);
    },
  } as unknown as OrderService;
  let sent: LlmRequest | undefined;
  const llm: LlmClient = {
    generate: async (req) => {
      sent = req;
      return { text: '초안', model: 'fake', inputTokens: 1, outputTokens: 1, finishReason: 'STOP' };
    },
  };
  const hit: SearchHit = { chunkId: 1, documentId: 1, title: '배송 안내', accessRole: 'agent', section: '3. 배송 지연', sourceUri: 'docs/shipping_policy.md', content: '[배송 안내 > 3. 배송 지연]\n...', score: 0.03, similarity: 0.7 };
  const searcher: Searcher = { hybridSearch: async () => [hit], bestSimilarity: async () => 0.7 }; // step08: 관련성 문턱(0.55) 통과
  return { svc: new AssistantService(ticketService, orderService, llm, searcher, () => '2026-12-03'), calls, sent: () => sent };
}

describe('AssistantService.context (step04)', () => {
  it('주문 문의 → 주문 조회 + 사실이 <orders> 로 (step07: <documents> 다음, <ticket> 앞), 응답에도 orderFacts', async () => {
    const { svc, calls, sent } = service();
    const res = await svc.draft(1);
    expect(calls).toEqual(['김민수']);
    expect(res.orderFacts).toEqual(['주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**']);
    expect(sent()!.userMessage).toContain('</documents>\n<orders>\n주문 1001');
    expect(sent()!.userMessage).toContain('</orders>\n<ticket>');
    expect(sent()!.system).toContain('날짜를 다시 계산하지 말고');
  });

  it('로그인 문의 → 주문을 조회하지 않고 <orders> 도 없다', async () => {
    const { svc, calls } = service();
    const ctx = await svc.context(2);
    expect(calls).toEqual([]);
    expect(ctx.orderFacts).toEqual([]);
    expect(request(ctx).userMessage).not.toContain('<orders>');
    expect(request(ctx).userMessage).toContain('</documents>\n<ticket>');
  });
});
