import type { ErrorRequestHandler } from 'express';
import { ZodError } from 'zod';
import { EmbeddingServerError, EmbeddingUnavailableError, LlmServerError, LlmUnavailableError } from '../ai/errors';
import { isDbUnavailable } from '../db/pool';
import { log } from '../log';
import { SearchUnavailableError } from '../rag/retriever';
import { AiResponseError, BadRequestError, NotFoundError } from './errors';

/**
 * 에러 → HTTP 응답 한 곳 (= @RestControllerAdvice + ProblemDetail).
 * 응답 모양도 Spring 의 ProblemDetail(RFC 9457) 과 같게: { type, title, status, detail, instance }
 *
 * Express 는 인자가 4개인 미들웨어를 에러 처리기로 본다. 라우터 뒤에 등록해야 한다.
 */
export const errorHandler: ErrorRequestHandler = (err, req, res, next) => {
  if (res.headersSent) {
    next(err); // 이미 응답을 보내기 시작함 (SSE 등) → Express 기본 처리(연결 종료)
    return;
  }

  const problem = (status: number, detail: string, extra: Record<string, unknown> = {}) => {
    res
      .status(status)
      .type('application/problem+json')
      .json({ type: 'about:blank', title: TITLES[status] ?? 'Error', status, detail, instance: req.originalUrl, ...extra });
  };

  if (err instanceof NotFoundError) return problem(404, err.message);
  if (err instanceof BadRequestError) return problem(400, err.message);
  if (err instanceof ZodError) {
    // @Valid 실패. 어떤 필드가 왜 틀렸는지 같이 돌려준다
    const errors = err.issues.map((i) => ({ field: i.path.join('.'), message: i.message }));
    return problem(400, 'Invalid request content.', { errors });
  }
  // express.json() 이 본문 JSON 을 못 읽음
  if (typeof err === 'object' && err !== null && 'type' in err && err.type === 'entity.parse.failed') {
    return problem(400, '요청 본문이 올바른 JSON 이 아닙니다.');
  }

  /** AI 응답을 쓸 수 없는 경우 (거절, 잘림, 분류 JSON 깨짐) */
  if (err instanceof AiResponseError) return problem(422, err.message);

  /** LLM 서버 다운 / 타임아웃: 운영에서 가장 흔한 장애 → 503 */
  if (err instanceof LlmUnavailableError) {
    log.error(`${err.message} (ollama serve / vLLM 컨테이너 상태 확인)`);
    return problem(503, 'AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.');
  }
  /** LLM 서버가 에러 응답 (모델 이름 틀림 등) → 502 */
  if (err instanceof LlmServerError) {
    log.error(`LLM 서버 오류 status=${err.statusCode} body=${err.message}`);
    return problem(502, 'AI 서비스 오류입니다.');
  }

  /**
   * step06: 임베딩 서버 장애 → 503 + 어느 단계인지 (DESIGN "의존성 장애는 503 + 어느 단계인지").
   * 상담원 화면·운영자는 stage 로 "LLM 이 아니라 임베딩이 문제" 를 바로 안다.
   */
  if (err instanceof EmbeddingUnavailableError) {
    log.error(`${err.message} (ollama serve / 임베딩 서버 상태, ollama pull bge-m3 확인)`);
    return problem(503, '임베딩 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.', { stage: 'embedding' });
  }
  /** 임베딩 서버 에러 응답 (모델 없음 404 등) 또는 차원 불일치 → 502 */
  if (err instanceof EmbeddingServerError) {
    log.error(`임베딩 서버 오류 status=${err.statusCode} body=${err.message}`);
    return problem(502, '임베딩 서비스 오류입니다.', { stage: 'embedding' });
  }

  /**
   * step07: 검색 단계 장애 (질문 임베딩 실패, 검색 SQL 실패) → 503 + stage "search" (= 08 의 search_error).
   * 같은 임베딩 서버 다운이어도 등록(step06)은 "embedding", 초안·검색은 "search" — 어느 기능이 멈췄는지 보인다.
   */
  if (err instanceof SearchUnavailableError) {
    log.error(`${err.message} (임베딩 서버·DB 상태 확인)`);
    return problem(503, '문서 검색에 실패했습니다. 잠시 후 다시 시도해주세요.', { stage: 'search' });
  }

  /**
   * step10 후속: 운영 중 DB 장애 → 503 + stage "db" (세 언어 같은 모양).
   * 전에는 500 "서버 오류" 였다 — 버그(500)와 의존성 장애(503)가 화면·재시도 정책에서 구분되지 않았다.
   * LLM·임베딩 오류는 위에서 각자 클래스로 걸러지므로 여기 오는 연결 오류는 DB 것이다.
   */
  if (isDbUnavailable(err)) {
    log.error(`DB 연결 실패 ${req.method} ${req.originalUrl}: ${(err as { code?: string }).code ?? (err as Error).message} (DB 컨테이너·네트워크 확인)`);
    return problem(503, 'DB 에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.', { stage: 'db' });
  }

  log.error(`처리하지 못한 오류 ${req.method} ${req.originalUrl}`, err);
  return problem(500, '서버 오류입니다.');
};

const TITLES: Record<number, string> = {
  400: 'Bad Request',
  404: 'Not Found',
  422: 'Unprocessable Content',
  500: 'Internal Server Error',
  502: 'Bad Gateway',
  503: 'Service Unavailable',
};
