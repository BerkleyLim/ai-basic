import { z } from 'zod';
import { ACCESS_ROLES } from './chunker';

/**
 * 문서 등록 (step06) 의 요청·응답 모양. 필드 이름은 Spring 판과 같다.
 * 테이블: support_node.document / support_node.document_chunk (documentRepository.ts)
 */

/** 등록·목록 응답 (= DocumentDto.Summary) */
export interface DocumentSummary {
  id: number;
  title: string;
  accessRole: string;
  sourceUri: string;
  chunkCount: number;
  /** 어떤 모델로 만든 벡터인지. 모델을 바꾸면 이 값이 다른 문서가 재등록 대상 */
  embeddingModel: string | null;
}

/** @NotBlank 와 같은 뜻 (ticket 모듈 것을 가져다 쓰지 않는다 — rag 는 ticket 을 모른다) */
const notBlank = z
  .string({ error: (issue) => (issue.input === undefined ? '필수 값입니다' : '문자열이어야 합니다') })
  .refine((s) => s.trim().length > 0, { error: '공백일 수 없습니다' });

/** POST /documents 본문. accessRole 은 agent(상담원 공개) | admin(내부 전용) 만 */
export const CreateDocumentRequest = z.object({
  title: notBlank,
  accessRole: z.enum(ACCESS_ROLES, { error: 'agent 또는 admin 이어야 합니다' }),
  sourceUri: notBlank,
  body: notBlank,
});
export type CreateDocumentRequest = z.infer<typeof CreateDocumentRequest>;

/** GET /documents/search 쿼리 (step07). q 필수, k 는 1~20 (기본 4). 쿼리 문자열은 전부 문자열이라 coerce 로 숫자 변환 */
export const SearchQuery = z.object({
  q: notBlank,
  k: z.coerce.number().int().min(1).max(20).default(4),
});
export type SearchQuery = z.infer<typeof SearchQuery>;
