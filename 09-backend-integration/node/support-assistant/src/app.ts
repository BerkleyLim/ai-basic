import express, { type Express } from 'express';
import type pg from 'pg';
import type { EmbeddingClient } from './ai/embeddingClient';
import type { LlmClient } from './ai/llmClient';
import { assistantRouter } from './assistant/assistantRouter';
import { AssistantService, DEFAULT_GUARD, type GuardSettings } from './assistant/assistantService';
import { ClassificationRepository } from './assistant/classify/classificationRepository';
import { ClassificationService } from './assistant/classify/classificationService';
import type { Today } from './assistant/clock';
import { mcpRouter } from './assistant/mcp/mcpRouter';
import { errorHandler } from './common/errorHandler';
import { OrderRepository } from './order/orderRepository';
import type { HealthChecker } from './ops/health';
import { createMetrics, type Metrics } from './ops/metrics';
import { opsRouter } from './ops/opsRouter';
import { OrderService } from './order/orderService';
import { documentRouter } from './rag/documentRouter';
import { DocumentRepository } from './rag/documentRepository';
import { DocumentService } from './rag/documentService';
import { Retriever } from './rag/retriever';
import { ticketRouter } from './ticket/ticketRouter';
import { TicketRepository } from './ticket/ticketRepository';
import { TicketService } from './ticket/ticketService';

/**
 * 객체 조립 (= Spring 컨테이너가 해 주던 생성자 주입을 손으로).
 * pool, llmClient, embeddingClient, today 를 밖에서 받으니 테스트에서는 가짜를 넣을 수 있다.
 */
export function createApp(
  pool: pg.Pool,
  llmClient: LlmClient,
  embeddingClient: EmbeddingClient,
  today?: Today,
  guard: GuardSettings = DEFAULT_GUARD, // step08: 관련성 문턱·내부 금액 (server.ts 가 기동 때 계산)
  ops: { metrics?: Metrics; health?: HealthChecker } = {}, // step09: 지표 레지스트리·헬스체크 (테스트는 가짜 서버로)
): Express {
  // step09: 지표는 앱마다 레지스트리 하나. AssistantService 가 기록하고 GET /metrics 가 읽는다
  const metrics = ops.metrics ?? createMetrics();

  // step00: 기존 서비스 / step04: 기존 주문 시스템 (조회 전용)
  const ticketService = new TicketService(new TicketRepository(pool));
  const orderService = new OrderService(new OrderRepository(pool));

  // step07: 문서 검색 (질문 임베딩 + 하이브리드 검색, 권한은 SQL WHERE)
  const retriever = new Retriever(pool, embeddingClient);

  // step01~04, 07: AI 기능 (ticket·order·rag 를 쓰지만, 그쪽은 이쪽을 모른다)
  const assistantService = new AssistantService(ticketService, orderService, llmClient, retriever, today, guard, metrics);
  const classificationService = new ClassificationService(pool, ticketService, llmClient, new ClassificationRepository(pool));

  // step06: 문서 등록 (rag 는 ticket·assistant 를 모른다. 임베딩만 안다)
  const documentService = new DocumentService(pool, embeddingClient, new DocumentRepository(pool));

  const app = express();
  app.use(express.json());
  app.use(opsRouter(metrics, ops.health)); // step09: /health/live, /health/ready, /health, /metrics
  app.use('/tickets', ticketRouter(ticketService));
  app.use('/assistant', assistantRouter(assistantService, classificationService));
  app.use('/mcp', mcpRouter(ticketService, orderService)); // step05: 같은 서비스를 MCP 툴로도
  app.use('/documents', documentRouter(documentService, retriever)); // step07: GET /documents/search
  app.use(errorHandler); // 라우터 뒤에 (= @RestControllerAdvice)
  return app;
}
