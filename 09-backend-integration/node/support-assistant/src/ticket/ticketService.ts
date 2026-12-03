import { NotFoundError } from '../common/errors';
import type { AnswerRequest, CreateTicketRequest, Ticket } from './ticket';
import type { TicketRepository } from './ticketRepository';

/** 문의 서비스 (step00, = TicketService). AI 를 모른다. */
export class TicketService {
  constructor(private readonly repository: TicketRepository) {}

  findAll(): Promise<Ticket[]> {
    return this.repository.findAll();
  }

  async get(id: number): Promise<Ticket> {
    const ticket = await this.repository.findById(id);
    if (!ticket) throw new NotFoundError(`문의를 찾을 수 없습니다. id=${id}`);
    return ticket;
  }

  create(req: CreateTicketRequest): Promise<Ticket> {
    return this.repository.insert(req);
  }

  async answer(id: number, req: AnswerRequest): Promise<Ticket> {
    const ticket = await this.repository.answer(id, req.answer);
    if (!ticket) throw new NotFoundError(`문의를 찾을 수 없습니다. id=${id}`);
    return ticket;
  }
}
