/**
 * 진입점 (= SupportAssistantApplication.main).
 *
 *   cd 09-backend-integration/node/support-assistant
 *   npm install
 *   npm run dev          # http://localhost:8091
 *
 * Docker (step09): docker build -t support-assistant-node:0.9 . → steps/step09-ops.md
 *
 * 순서: 설정 → DB 풀 → 테이블 준비 + 샘플 문의·주문 → LLM·임베딩 클라이언트 → Express 앱 → listen
 * 문서(FAQ·규정)는 기동 때 넣지 않는다 → POST /documents/sample (임베딩 서버가 꺼져 있어도 앱은 뜬다)
 */
import { createEmbeddingClient, createLlmClient } from './ai';
import { createApp } from './app';
import { internalOnlyAmounts } from './assistant/guard/guardrails';
import { initClassificationSchema } from './assistant/classify/classificationRepository';
import { loadConfig } from './config';
import { createPool } from './db/pool';
import { log } from './log';
import { HealthChecker } from './ops/health';
import { createMetrics } from './ops/metrics';
import { initOrderSchema, OrderRepository } from './order/orderRepository';
import { initDocumentSchema } from './rag/documentRepository';
import { loadSampleDocs } from './rag/sampleDocs';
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
// step06: 문서·조각 테이블 (pgvector). 테이블만 만들고 문서는 넣지 않는다
await initDocumentSchema(pool);

const llmClient = createLlmClient(config.ai);
const embeddingClient = createEmbeddingClient(config.embedding);
// step08: 내부 문서에만 있는 금액 = 출력 가드레일 internal_leak 의 표지 (샘플 문서로 계산, = 06 LEAK_MARKERS)
const docs = await loadSampleDocs();
const leakMarkers = internalOnlyAmounts(
  docs.filter((d) => d.accessRole === 'admin').map((d) => d.body),
  docs.filter((d) => d.accessRole !== 'admin').map((d) => d.body),
);
log.info(`guard minSimilarity=${config.guard.minSimilarity} leakMarkers=${[...leakMarkers].join(',')} logPrompts=${config.guard.logPrompts}`);
// step09: 지표 (Node 프로세스 기본 지표 포함) + readiness 헬스체크 대상
const metrics = createMetrics({ defaultMetrics: true });
const health = new HealthChecker({
  pool,
  llm: { baseUrl: config.ai.local.baseUrl, model: config.ai.local.model, apiKey: config.ai.local.apiKey },
  embedding: { baseUrl: config.embedding.baseUrl, model: config.embedding.model, apiKey: config.embedding.apiKey },
  timeoutMs: config.healthTimeoutMs,
});
const app = createApp(pool, llmClient, embeddingClient, undefined, { ...config.guard, leakMarkers }, { metrics, health });

const server = app.listen(config.port, () => {
  log.info(
    `support-assistant (node) http://localhost:${config.port} ` +
      `mcp=POST /mcp llm=${config.ai.provider} model=${config.ai.local.model} baseUrl=${config.ai.local.baseUrl} timeoutMs=${config.ai.local.timeoutMs} ` +
      `embedding=${config.embedding.model}(${config.embedding.dims}) embeddingBaseUrl=${config.embedding.baseUrl} ` +
      `ops=GET /health/live,/health/ready,/metrics`,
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
