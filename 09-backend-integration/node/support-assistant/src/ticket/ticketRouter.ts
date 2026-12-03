import { Router } from 'express';
import { parseId } from '../common/params';
import { AnswerRequest, CreateTicketRequest } from './ticket';
import type { TicketService } from './ticketService';

/**
 * step00: AI 없는 "기존 서비스" API (= TicketController). 여기에 AI 기능을 옆에 붙여 나간다.
 *
 * Express 5 는 async 핸들러가 던진 에러를 자동으로 에러 미들웨어(errorHandler)로 넘긴다
 * (= @RestControllerAdvice 로 가는 것). 그래서 try/catch 를 핸들러마다 쓰지 않는다.
 */
export function ticketRouter(ticketService: TicketService): Router {
  const router = Router();

  router.get('/', async (_req, res) => {
    res.json(await ticketService.findAll());
  });

  router.get('/:id', async (req, res) => {
    res.json(await ticketService.get(parseId(req.params.id)));
  });

  router.post('/', async (req, res) => {
    const body = CreateTicketRequest.parse(req.body); // @Valid: 실패하면 ZodError → 400
    res.status(201).json(await ticketService.create(body));
  });

  /** 상담원이 (AI 초안을 검토/수정한 뒤) 최종 답변을 등록 */
  router.post('/:id/answer', async (req, res) => {
    const body = AnswerRequest.parse(req.body);
    res.json(await ticketService.answer(parseId(req.params.id), body));
  });

  return router;
}
