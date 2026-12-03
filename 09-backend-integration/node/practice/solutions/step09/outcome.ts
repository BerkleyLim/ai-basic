/**
 * Step09 실습: 초안 결과 → 지표 라벨 outcome (llm_requests_total{outcome})
 *
 * 배경: 운영 알림(07-llmops/monitoring/alerts.yml)은 "최근 5분 오류율" 을 이렇게 계산한다.
 *   increase(llm_requests_total{outcome=~".*_error"}[5m]) / increase(llm_requests_total[5m])
 * 그래서 초안 요청 하나가 끝날 때마다 **어떤 outcome 으로 셀지** 정하는 함수가 필요하다.
 *   - ok           : LLM 이 초안을 썼고 가드레일 통과
 *   - needs_review : LLM 이 썼지만 위반·인젝션 → 상담원 검토
 *   - no_doc       : 근거 문서 0건 / 관련성 문턱 미만 → LLM 을 안 불렀다 (응답의 model 이 '')
 *   - search_error : 검색 단계 장애 (임베딩 서버·검색 SQL) → 503
 *   - llm_error    : LLM 단계 장애 (연결 실패 503, 서버 오류 502, 거절·잘림 422)
 *   - null (세지 않음): 문의 없음 404, 잘못된 요청 400, 상담원이 끊음, 모르는 예외
 *     → 404·400 은 **사용자 오류**다. 장애 알림에 섞으면 잘못된 id 를 많이 넣는 사람 때문에 새벽에 알림이 울린다.
 *
 * ALL_OUTCOMES: 앱이 뜰 때 이 목록으로 라벨을 **0 으로 미리 만든다**. 라벨은 처음 inc() 할 때 생기는데,
 * Prometheus increase() 는 "없다가 1 로 생긴" 시계열을 증가로 보지 않아 **첫 장애에 알림이 안 울린다** (07 카오스 훈련에서 실제로 겪음).
 * 08 Python 판의 mcp_error 는 뺀다 — 이 앱은 초안 흐름에서 MCP 를 부르지 않는다.
 *
 * 할 일: TODO 를 채워서 test/step09/outcome.test.ts 를 전부 초록으로.
 *   npx vitest run test/step09
 * 막히면: solutions/step09/outcome.ts, 완성본: node/support-assistant/src/ops/metrics.ts
 */

// ── 완성본의 예외 클래스 (주어짐. 고치지 않는다) ──
/** 404 */
export class NotFoundError extends Error {
  override name = 'NotFoundError';
}
/** 400 */
export class BadRequestError extends Error {
  override name = 'BadRequestError';
}
/** 422: 거절·길이 제한으로 잘림 */
export class AiResponseError extends Error {
  override name = 'AiResponseError';
}
/** 503: LLM 서버 연결 실패·타임아웃 */
export class LlmUnavailableError extends Error {
  override name = 'LlmUnavailableError';
}
/** 502: LLM 서버가 에러 응답 */
export class LlmServerError extends Error {
  override name = 'LlmServerError';
}
/** 상담원이 스트리밍 중에 끊음 (응답할 곳 없음) */
export class LlmCancelledError extends Error {
  override name = 'LlmCancelledError';
}
/** 503 + stage "search": 질문 임베딩 실패, 검색 SQL 실패 */
export class SearchUnavailableError extends Error {
  override name = 'SearchUnavailableError';
}

/** 초안 응답에서 outcome 판정에 쓰는 두 필드 (완성본 DraftResponse 의 일부) */
export interface DraftResult {
  /** LLM 을 안 불렀으면 '' (근거 0건·문턱 미만) */
  model: string;
  needsReview: boolean;
}

export type Outcome = 'ok' | 'no_doc' | 'needs_review' | 'search_error' | 'llm_error';

export const ALL_OUTCOMES: readonly Outcome[] = ['ok', 'no_doc', 'needs_review', 'search_error', 'llm_error'];

export function outcomeOf(resultOrError: DraftResult | unknown): Outcome | null {
  if (resultOrError instanceof SearchUnavailableError) return 'search_error';
  if (resultOrError instanceof LlmUnavailableError || resultOrError instanceof LlmServerError || resultOrError instanceof AiResponseError) {
    return 'llm_error';
  }
  if (resultOrError instanceof Error || typeof resultOrError !== 'object' || resultOrError === null) return null;
  if (!('model' in resultOrError) || !('needsReview' in resultOrError)) return null;
  if (resultOrError.model === '') return 'no_doc';
  return resultOrError.needsReview ? 'needs_review' : 'ok';
}
