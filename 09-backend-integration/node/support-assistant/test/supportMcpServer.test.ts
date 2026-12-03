import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import type { CallToolResult } from '@modelcontextprotocol/sdk/types.js';
import { describe, expect, it } from 'vitest';
import { createSupportMcpServer } from '../src/assistant/mcp/supportMcpServer';
import { NotFoundError } from '../src/common/errors';
import type { Order } from '../src/order/order';
import type { OrderService } from '../src/order/orderService';
import type { Ticket } from '../src/ticket/ticket';
import type { TicketService } from '../src/ticket/ticketService';

/**
 * step05: MCP 툴 4개. HTTP 없이 SDK 의 InMemoryTransport 로 클라이언트 ↔ 서버를 바로 잇는다 (= MockMvc 처럼 서버를 안 띄우고).
 * 실제 HTTP(POST /mcp) 는 step05 문서의 "실행 & 확인" 에서 Python MCP 클라이언트로 확인.
 */
const ticket: Ticket = { id: 1, customerName: '김민수', title: '환불 문의', content: '...', status: 'OPEN', answer: null, createdAt: new Date('2026-12-03T00:00:00Z') };
const answered: Ticket = { ...ticket, id: 2, status: 'ANSWERED' };
const order: Order = { orderId: 1001, customerName: '김민수', item: '무선 이어폰', quantity: 1, status: 'DELAYED', orderedAt: '2026-11-21', deliveredAt: null, carrierNote: '물류센터 출고 지연' };

const ticketService = {
  findAll: async () => [ticket, answered],
  get: async (id: number) => {
    if (id !== 1) throw new NotFoundError(`문의를 찾을 수 없습니다. id=${id}`);
    return ticket;
  },
} as unknown as TicketService;
const orderService = {
  findByCustomer: async (name: string) => (name === '김민수' ? [order] : []),
  findById: async (id: number) => (id === 1001 ? order : null),
} as unknown as OrderService;

async function connect() {
  const [clientSide, serverSide] = InMemoryTransport.createLinkedPair();
  await createSupportMcpServer(ticketService, orderService).connect(serverSide);
  const client = new Client({ name: 'test', version: '0' });
  await client.connect(clientSide);
  return client;
}

const text = (r: unknown) => ((r as CallToolResult).content[0] as { text: string }).text;

describe('SupportMcpServer (step05)', () => {
  it('툴 4개, 이름·입력 스키마', async () => {
    const client = await connect();
    const { tools } = await client.listTools();
    expect(tools.map((t) => t.name).sort()).toEqual(['get_customer_orders', 'get_order_status', 'get_ticket', 'list_open_tickets']);
    const getTicket = tools.find((t) => t.name === 'get_ticket')!;
    expect(getTicket.inputSchema.required).toEqual(['ticketId']);
    expect(getTicket.annotations?.readOnlyHint).toBe(true);
  });

  it('조회 결과는 JSON 텍스트, OPEN 만 목록에', async () => {
    const client = await connect();
    expect(JSON.parse(text(await client.callTool({ name: 'get_ticket', arguments: { ticketId: 1 } }))).customerName).toBe('김민수');
    expect(JSON.parse(text(await client.callTool({ name: 'list_open_tickets', arguments: {} })))).toEqual([{ id: 1, customerName: '김민수', title: '환불 문의' }]);
    expect(JSON.parse(text(await client.callTool({ name: 'get_customer_orders', arguments: { customerName: '김민수' } })))[0].orderId).toBe(1001);
    expect(JSON.parse(text(await client.callTool({ name: 'get_order_status', arguments: { orderId: 1001 } }))).orderedAt).toBe('2026-11-21');
  });

  it('없는 데이터 → isError + 이유', async () => {
    const client = await connect();
    const t = await client.callTool({ name: 'get_ticket', arguments: { ticketId: 999 } });
    expect(t.isError).toBe(true);
    expect(text(t)).toBe('문의를 찾을 수 없습니다. id=999');
    const o = await client.callTool({ name: 'get_order_status', arguments: { orderId: 9999 } });
    expect(o.isError).toBe(true);
    expect(text(o)).toBe('주문 9999 를 찾을 수 없습니다');
  });

  it('잘못된 인자 → isError (zod 검증)', async () => {
    const client = await connect();
    const r = await client.callTool({ name: 'get_ticket', arguments: { ticketId: 'abc' } });
    expect(r.isError).toBe(true);
  });
});
