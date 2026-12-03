import { localhostHostValidation } from '@modelcontextprotocol/sdk/server/middleware/hostHeaderValidation.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { Router, type RequestHandler } from 'express';
import { log } from '../../log';
import type { OrderService } from '../../order/orderService';
import type { TicketService } from '../../ticket/ticketService';
import { createSupportMcpServer } from './supportMcpServer';

/**
 * POST /mcp — Streamable HTTP, **stateless** (step05).
 *
 * 요청마다 McpServer + Transport 를 새로 만들고 응답이 끝나면 닫는다 (SDK 예제 simpleStatelessStreamableHttp 와 같은 방식).
 *   - 세션 ID 를 메모리에 들고 있지 않으니 서버를 여러 대로 늘려도(로드밸런서) 그대로 동작한다 = REST 처럼
 *   - 툴 등록은 함수 4번 호출이라 매번 만들어도 가볍다
 *   - 서버가 먼저 알림을 보내는 기능(GET /mcp 의 SSE 스트림)은 쓰지 않는다 → GET/DELETE 는 405
 *
 * Spring AI 는 설정(protocol: STREAMABLE)으로 엔드포인트가 생겼지만, Node 는 라우터에 직접 붙인다 → 어떤 URL 이 열리는지 코드에 다 보인다.
 */
export function mcpRouter(ticketService: TicketService, orderService: OrderService): Router {
  const router = Router();

  // DNS rebinding 방어: Host 헤더가 localhost / 127.0.0.1 / [::1] 일 때만 (인증 없는 로컬 서버라서. SDK 의 createMcpExpressApp 기본값과 같다)
  router.use(localhostHostValidation());

  router.post('/', async (req, res) => {
    const server = createSupportMcpServer(ticketService, orderService);
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined }); // undefined = stateless
    res.on('close', () => {
      void transport.close();
      void server.close();
    });
    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body); // express.json() 이 이미 읽은 본문을 넘긴다
    } catch (err) {
      log.error('mcp request failed', err);
      if (!res.headersSent) {
        res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal server error' }, id: null });
      }
    }
  });

  const notAllowed: RequestHandler = (_req, res) => {
    res.status(405).set('Allow', 'POST').json({ jsonrpc: '2.0', error: { code: -32000, message: 'Method not allowed.' }, id: null });
  };
  router.get('/', notAllowed);
  router.delete('/', notAllowed);

  return router;
}
