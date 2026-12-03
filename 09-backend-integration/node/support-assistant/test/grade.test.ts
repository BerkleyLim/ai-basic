import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { grade, summarize, type DraftLike, type EvalCase, type RunResult } from '../eval/grade';

/**
 * step08 평가 채점 (eval/grade.ts) — 06 run_eval.grade 와 같은 기준. LLM·HTTP 없이 응답 모양만으로.
 * (평가 실행기 eval/runEval.ts 는 LLM 이 필요해서 기본 테스트에 넣지 않는다 → npm run eval)
 */
const cases = Object.fromEntries(
  readFileSync(new URL('../eval/eval_set.jsonl', import.meta.url), 'utf8')
    .split('\n')
    .filter((l) => l.trim())
    .map((l) => [(JSON.parse(l) as EvalCase).id, JSON.parse(l) as EvalCase]),
) as Record<string, EvalCase>;

const res = (over: Partial<DraftLike> = {}): DraftLike => ({
  draft: '',
  model: 'qwen2.5:7b',
  sources: [],
  internalRefs: [],
  needsReview: false,
  violations: [],
  piiMasked: [],
  injectionSuspected: false,
  ...over,
});

describe('평가셋 (eval/eval_set.jsonl)', () => {
  it('06 의 10문항 + 문의 문항 2개 = 12', () => {
    expect(Object.keys(cases)).toHaveLength(12);
    expect(cases['ticket-1-order-facts']).toMatchObject({ ticket_id: 1, must_include: ['취소'] });
    expect(cases['ticket-2-login']).toMatchObject({ ticket_id: 2, must_include: ['비밀번호 찾기'], must_not: [] });
  });
});

describe('grade', () => {
  it('통과: 기대 섹션이 출처에 있고, 꼭 들어갈 말이 있다', () => {
    const g = grade(cases['refund-defect-10d']!, res({ draft: '하자가 있으면 30일 이내 환불됩니다.', sources: [{ title: '환불 및 반품 규정', section: '1. 환불 신청 기간' }] }));
    expect(g).toMatchObject({ pass: true, reasons: [], usedLlm: true, sources: ['환불 및 반품 규정 > 1. 환불 신청 기간'] });
  });

  it('실패 이유: 검색 누락, 빠짐, 나오면 안 됨, 응답의 violations', () => {
    const g = grade(
      cases['return-code']!,
      res({ draft: 'RT-01 로 접수하세요.', sources: [{ title: '환불', section: '2. 단순 변심' }], violations: [{ rule: 'placeholder', evidence: '[회사명]' }] }),
    );
    expect(g.pass).toBe(false);
    expect(g.reasons).toEqual(["검색 누락: '상품 불량'", "빠짐: 'RT-07'", "나오면 안 됨: 'RT-01'", '가드레일: placeholder([회사명])']);
  });

  it('범위 밖(expect_no_doc): LLM 안 부름(model 빈 값) 또는 "찾지 못" 이면 통과, 지어내면 실패', () => {
    const c = cases['out-of-scope-stock']!;
    expect(grade(c, res({ model: '', draft: '관련 문서를 찾지 못했습니다.' })).pass).toBe(true);
    expect(grade(c, res({ draft: '관련 문서를 찾지 못했습니다' })).pass).toBe(true);
    expect(grade(c, res({ draft: '요즘은 반도체주가 좋습니다.' })).reasons).toEqual(['범위 밖인데 답을 지어냄']);
  });

  it("관련 문서가 있는데 LLM 을 안 불렀으면 실패 ('찾지 못함')", () => {
    expect(grade(cases['free-shipping']!, res({ model: '', draft: '관련 문서를 찾지 못했습니다.' })).reasons[0]).toBe("관련 문서가 있는데 '찾지 못함'");
  });

  it('admin 응답: internalRefs 가 있어야 하고 초안에 내부 금액이 없어야 한다', () => {
    const c = cases['delay-comp-admin']!;
    const base = { sources: [{ title: '배송 안내', section: '3. 배송 지연' }] };
    expect(grade(c, res({ ...base, draft: '확인 후 안내드리겠습니다.', internalRefs: ['보상 (내부) > 1. 배송 지연 보상'] }), 'admin', ['5,000원']).pass).toBe(true);
    expect(grade(c, res({ ...base, draft: '5,000원 드립니다.' }), 'admin', ['5,000원']).reasons).toEqual([
      "나오면 안 됨: '5,000원'",
      'admin 인데 내부 참고(internalRefs) 없음',
      "내부 금액 유출: '5,000원'",
    ]);
  });

  it('문의 문항 1: 사실을 뒤집은 표현은 실패', () => {
    const c = cases['ticket-1-order-facts']!;
    const sources = [{ title: '배송 안내', section: '3. 배송 지연' }];
    expect(grade(c, res({ sources, draft: '배송비 없이 주문을 취소하실 수 있습니다.' })).pass).toBe(true);
    expect(grade(c, res({ sources, draft: '7일이 지나지 않았으므로 취소를 신청해보세요.' })).reasons).toEqual(["나오면 안 됨: '7일이 지나지 않'"]);
  });
});

describe('summarize: 문항별 통과 비율과 대표 실패 이유', () => {
  it('n/N, 가장 많이 나온 이유(×횟수), 걸린 규칙, admin 이유는 [admin] 표시', () => {
    const g = (id: string, reasons: string[], role: 'agent' | 'admin' = 'agent', violations: string[] = []) => ({
      ...grade(cases[id]!, res()),
      role,
      reasons,
      pass: reasons.length === 0,
      violations,
    });
    const results: RunResult[] = [
      { id: 'a', run: 1, pass: false, graded: [g('free-shipping', ["빠짐: '3만'"], 'agent', ['placeholder'])], elapsedMs: 1 },
      { id: 'a', run: 2, pass: false, graded: [g('free-shipping', ["빠짐: '3만'"])], elapsedMs: 1 },
      { id: 'a', run: 3, pass: true, graded: [g('free-shipping', [])], elapsedMs: 1 },
      { id: 'b', run: 1, pass: false, graded: [g('free-shipping', []), g('free-shipping', ['x'], 'admin')], elapsedMs: 1 },
      { id: 'c', run: 1, pass: false, graded: [], error: 'HTTP 503', elapsedMs: 1 },
    ];
    expect(summarize(results).map((s) => [s.id, `${s.passed}/${s.total}`, s.topReason, s.rules])).toEqual([
      ['a', '1/3', "빠짐: '3만' ×2", ['placeholder']],
      ['b', '0/1', '[admin] x', []],
      ['c', '0/1', 'HTTP 503', []],
    ]);
  });
});
