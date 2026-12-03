import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { CallToolResult } from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';
import { NotFoundError } from '../../common/errors';
import { log } from '../../log';
import type { OrderService } from '../../order/orderService';
import type { TicketService } from '../../ticket/ticketService';

/**
 * 이 앱의 조회 기능을 MCP 툴로 노출 (step05, = SupportMcpTools.java). Claude Code · Codex · 다른 앱의 LLM 이 붙어서 쓴다.
 *
 * 02 단계에서는 Python 으로 **별도 MCP 서버**를 만들었다. 여기서는 **기존 백엔드가 자기 기능을 툴로 내놓는** 실무 패턴:
 *   - 툴은 기존 Service 를 그대로 호출한다 (비즈니스 로직 중복 없음)
 *   - **조회만** 노출한다. 답변 등록·환불 같은 쓰기 툴은 없다 (LLM 이 잘못 골라도 데이터가 안 바뀌게 — 05 Agent)
 *   - 툴 설명(description)은 API 문서이자 프롬프트 (02 실습 ex04: 설명이 선택을 바꾼다). Spring 판과 같은 문구
 *
 * Spring 은 @McpTool 을 붙이면 자동 스캔되지만, Node 는 registerTool 로 **손으로 등록**한다 (= 컴포넌트 스캔 없음).
 * 입력 스키마는 zod 로 적는다 → SDK 가 JSON Schema 로 바꿔 tools/list 에 싣고, tools/call 인자를 검증한다.
 * 툴 함수가 던진 에러는 SDK 가 잡아서 { isError: true, content: [에러 메시지] } 로 돌려준다.
 */
export const MCP_SERVER_INFO = { name: 'support-node', version: '0.5.0' };
const INSTRUCTIONS = '고객지원 문의와 주문을 조회하는 툴. 조회만 가능하고 수정은 할 수 없다.';

/** 결과는 JSON 텍스트 한 덩어리 (Spring AI 도 반환 객체를 JSON 문자열로 보낸다) */
function json(value: unknown): CallToolResult {
  return { content: [{ type: 'text', text: JSON.stringify(value) }] };
}

/** 조회 전용 표시 (MCP 툴 annotations). 클라이언트가 "이 툴은 안전" 이라고 판단하는 힌트일 뿐, 강제는 아니다 */
const READ_ONLY = { readOnlyHint: true, destructiveHint: false, openWorldHint: false };

export function createSupportMcpServer(ticketService: TicketService, orderService: OrderService): McpServer {
  const server = new McpServer(MCP_SERVER_INFO, { instructions: INSTRUCTIONS });

  server.registerTool(
    'get_ticket',
    {
      description: '고객 문의 1건을 ID 로 조회한다. 문의 제목, 내용, 고객 이름, 처리 상태를 돌려준다.',
      inputSchema: { ticketId: z.number().int().describe('문의 ID') },
      annotations: READ_ONLY,
    },
    async ({ ticketId }) => {
      log.info(`mcp tool=get_ticket ticketId=${ticketId}`);
      return json(await ticketService.get(ticketId)); // 없으면 NotFoundError → isError
    },
  );

  server.registerTool(
    'list_open_tickets',
    {
      description: '아직 처리되지 않은(OPEN) 문의 목록을 조회한다. 문의 ID, 고객 이름, 제목만 돌려준다.',
      annotations: READ_ONLY,
    },
    async () => {
      log.info('mcp tool=list_open_tickets');
      const tickets = await ticketService.findAll();
      // 목록용 요약 (내용은 빼서 LLM 입력을 줄인다) = record OpenTicket
      return json(tickets.filter((t) => t.status === 'OPEN').map((t) => ({ id: t.id, customerName: t.customerName, title: t.title })));
    },
  );

  server.registerTool(
    'get_customer_orders',
    {
      description: '고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문·배송·환불 문의에 사용.',
      inputSchema: { customerName: z.string().describe('고객 이름 (예: 김민수)') },
      annotations: READ_ONLY,
    },
    async ({ customerName }) => {
      log.info(`mcp tool=get_customer_orders customerName=${customerName}`);
      return json(await orderService.findByCustomer(customerName));
    },
  );

  server.registerTool(
    'get_order_status',
    {
      description: '주문번호로 주문 1건의 상품, 수량, 배송 상태, 주문일, 배송완료일을 조회한다.',
      inputSchema: { orderId: z.number().int().describe('주문번호 (예: 1001)') },
      annotations: READ_ONLY,
    },
    async ({ orderId }) => {
      log.info(`mcp tool=get_order_status orderId=${orderId}`);
      const order = await orderService.findById(orderId);
      if (!order) throw new NotFoundError(`주문 ${orderId} 를 찾을 수 없습니다`);
      return json(order);
    },
  );

  return server;
}
