import express, { type Express } from 'express';
import type pg from 'pg';
import type { LlmClient } from './ai/llmClient';
import { assistantRouter } from './assistant/assistantRouter';
import { AssistantService } from './assistant/assistantService';
import { ClassificationRepository } from './assistant/classify/classificationRepository';
import { ClassificationService } from './assistant/classify/classificationService';
import { errorHandler } from './common/errorHandler';
import { ticketRouter } from './ticket/ticketRouter';
import { TicketRepository } from './ticket/ticketRepository';
import { TicketService } from './ticket/ticketService';

/**
 * 객체 조립 (= Spring 컨테이너가 해 주던 생성자 주입을 손으로).
 * pool, llmClient 를 밖에서 받으니 테스트에서는 가짜를 넣을 수 있다.
 */
export function createApp(pool: pg.Pool, llmClient: LlmClient): Express {
  // step00: 기존 서비스
  const ticketService = new TicketService(new TicketRepository(pool));

  // step01~03: AI 기능 (ticket 을 쓰지만, ticket 은 이쪽을 모른다)
  const assistantService = new AssistantService(ticketService, llmClient);
  const classificationService = new ClassificationService(pool, ticketService, llmClient, new ClassificationRepository(pool));

  const app = express();
  app.use(express.json());
  app.use('/tickets', ticketRouter(ticketService));
  app.use('/assistant', assistantRouter(assistantService, classificationService));
  app.use(errorHandler); // 라우터 뒤에 (= @RestControllerAdvice)
  return app;
}
