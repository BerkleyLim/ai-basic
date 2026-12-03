/**
 * 진입점 (= SupportAssistantApplication.main).
 *
 *   cd 09-backend-integration/node/support-assistant
 *   npm install
 *   npm run dev          # http://localhost:8091
 *
 * 순서: 설정 → DB 풀 → 테이블 준비 + 샘플 문의·주문 → LLM 클라이언트 → Express 앱 → listen
 */
import { createLlmClient } from './ai';
import { createApp } from './app';
import { initClassificationSchema } from './assistant/classify/classificationRepository';
import { loadConfig } from './config';
import { createPool } from './db/pool';
import { log } from './log';
import { initOrderSchema, OrderRepository } from './order/orderRepository';
import { seedOrders } from './order/orderSeed';
import { initTicketSchema, TicketRepository } from './ticket/ticketRepository';
import { seedTickets } from './ticket/ticketSeed';

const config = loadConfig();
const pool = createPool(config.databaseUrl);

// step00: 기존 서비스 테이블 + 샘플 (= ddl-auto + TicketDataInitializer)
await initTicketSchema(pool);
await seedTickets(new TicketRepository(pool));
// step03: AI 기능의 옆 테이블
await initClassificationSchema(pool);
// step04: 기존 주문 시스템 흉내 (조회 전용 샘플, = OrderDataInitializer)
await initOrderSchema(pool);
await seedOrders(new OrderRepository(pool));

const llmClient = createLlmClient(config.ai);
const app = createApp(pool, llmClient);

const server = app.listen(config.port, () => {
  log.info(
    `support-assistant (node) http://localhost:${config.port} ` +
      `mcp=POST /mcp llm=${config.ai.provider} model=${config.ai.local.model} baseUrl=${config.ai.local.baseUrl} timeoutMs=${config.ai.local.timeoutMs}`,
  );
});

// Ctrl+C / docker stop → 새 요청을 받지 않고, 커넥션 풀을 닫고 종료 (= Spring graceful shutdown)
for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => {
    log.info(`${signal} 받음, 종료 중...`);
    server.close(() => {
      void pool.end().then(() => process.exit(0));
    });
    setTimeout(() => process.exit(1), 10_000).unref(); // 스트리밍 중인 요청이 안 끝나면 10초 뒤 강제 종료
  });
}
