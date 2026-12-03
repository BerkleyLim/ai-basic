import { describe, expect, it } from 'vitest';
import {
  AiResponseError,
  ALL_OUTCOMES,
  BadRequestError,
  LlmCancelledError,
  LlmServerError,
  LlmUnavailableError,
  NotFoundError,
  outcomeOf,
  SearchUnavailableError,
  type Outcome,
} from '../../src/step09/outcome';

/**
 * Step09 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 라벨 이름은 08-integration/service/support_service.py 와 글자까지 같아야 한다 (07 알림 규칙을 그대로 쓰려고).
 */
describe('step09 outcomeOf / ALL_OUTCOMES', () => {
  it('ALL_OUTCOMES: 08 과 같은 이름·순서, mcp_error 는 없다 (이 앱은 초안 흐름에서 MCP 를 안 부른다)', () => {
    expect(ALL_OUTCOMES).toEqual(['ok', 'no_doc', 'needs_review', 'search_error', 'llm_error']);
    expect(ALL_OUTCOMES).not.toContain('mcp_error');
  });

  it('응답: LLM 을 썼으면 needsReview 로 ok / needs_review', () => {
    expect(outcomeOf({ model: 'qwen2.5:7b', needsReview: false })).toBe('ok');
    expect(outcomeOf({ model: 'qwen2.5:7b', needsReview: true })).toBe('needs_review');
  });

  it('응답: model 이 빈 값 = LLM 을 안 부름 → no_doc (인젝션 의심으로 needsReview 여도)', () => {
    expect(outcomeOf({ model: '', needsReview: false })).toBe('no_doc');
    expect(outcomeOf({ model: '', needsReview: true })).toBe('no_doc');
  });

  it('검색 단계 장애 → search_error', () => {
    expect(outcomeOf(new SearchUnavailableError('connect ECONNREFUSED 127.0.0.1:11434'))).toBe('search_error');
  });

  it('LLM 단계 장애 (503 연결 실패, 502 서버 오류, 422 거절·잘림) → llm_error', () => {
    expect(outcomeOf(new LlmUnavailableError('timeout'))).toBe('llm_error');
    expect(outcomeOf(new LlmServerError('model not found'))).toBe('llm_error');
    expect(outcomeOf(new AiResponseError('길이 제한으로 잘림'))).toBe('llm_error');
  });

  it('사용자 오류(404·400)·상담원이 끊음·모르는 예외·이상한 값은 세지 않는다 (null)', () => {
    expect(outcomeOf(new NotFoundError('문의 없음'))).toBeNull();
    expect(outcomeOf(new BadRequestError('id 형식'))).toBeNull();
    expect(outcomeOf(new LlmCancelledError('끊김'))).toBeNull();
    expect(outcomeOf(new Error('???'))).toBeNull();
    expect(outcomeOf(null)).toBeNull();
    expect(outcomeOf('ok')).toBeNull();
  });

  it('라벨 0 초기화 흉내: ALL_OUTCOMES 로 0 을 깔아 두면 첫 search_error 도 0 → 1 (증가로 보인다)', () => {
    const counter = new Map<Outcome, number>(ALL_OUTCOMES.map((o) => [o, 0]));
    expect(counter.get('search_error')).toBe(0); // 장애 전에도 시계열이 있다
    for (const x of [{ model: 'm', needsReview: false }, new SearchUnavailableError('x'), new NotFoundError('x')]) {
      const o = outcomeOf(x);
      if (o !== null) counter.set(o, (counter.get(o) ?? 0) + 1);
    }
    expect(Object.fromEntries(counter)).toEqual({ ok: 1, no_doc: 0, needs_review: 0, search_error: 1, llm_error: 0 });
  });
});
