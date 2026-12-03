import { z } from 'zod';

/**
 * 고객 문의 (step00). "기존 서비스의 데이터" 역할. AI 코드와 무관하다.
 * 테이블: support_node.ticket (Spring 의 support.ticket 과 같은 모양, 스키마만 분리)
 */

export const TICKET_STATUSES = ['OPEN', 'ANSWERED', 'CLOSED'] as const; // 접수 / 답변 완료 / 종료
export type TicketStatus = (typeof TICKET_STATUSES)[number];

/** 응답 DTO (= TicketDto.Response). 필드 이름은 Spring 과 같다. */
export interface Ticket {
  id: number;
  customerName: string;
  title: string;
  content: string;
  status: TicketStatus;
  /** 상담원이 최종 발송한 답변 (AI 초안을 검토/수정한 결과) */
  answer: string | null;
  createdAt: Date;
}

/** @NotBlank 와 같은 뜻: 문자열이고, 공백만 있으면 안 된다 */
const notBlank = z
  .string({ error: (issue) => (issue.input === undefined ? '필수 값입니다' : '문자열이어야 합니다') })
  .refine((s) => s.trim().length > 0, { error: '공백일 수 없습니다' });

/** 요청 검증 (= Bean Validation 이 붙은 record). parse 실패 → ZodError → 400 */
export const CreateTicketRequest = z.object({
  customerName: notBlank,
  title: notBlank,
  content: notBlank,
});
export type CreateTicketRequest = z.infer<typeof CreateTicketRequest>;

export const AnswerRequest = z.object({ answer: notBlank });
export type AnswerRequest = z.infer<typeof AnswerRequest>;
