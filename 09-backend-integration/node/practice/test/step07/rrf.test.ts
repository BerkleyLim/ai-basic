import { describe, expect, it } from 'vitest';
import { rrfFuse, type Hit } from '../../src/step07/rrf';

/**
 * Step07 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * vector = 벡터 검색 결과(유사도 순), keyword = 키워드 검색 결과(ts_rank 순) 라고 생각하면 된다.
 */
const h = (chunkId: number, score = 0.5): Hit => ({ chunkId, title: `조각${chunkId}`, score });
const ids = (hits: Hit[]) => hits.map((x) => x.chunkId);

describe('step07 rrfFuse', () => {
  it('두 목록 모두에 있는 조각이 맨 위 (점수 = 1/(60+2) + 1/(60+1))', () => {
    const vector = [h(1, 0.82), h(2, 0.80), h(3, 0.70)];
    const keyword = [h(2, 0.06), h(4, 0.03)];
    const fused = rrfFuse([vector, keyword], 4);
    expect(ids(fused)).toEqual([2, 1, 4, 3]);
    expect(fused[0]!.score).toBeCloseTo(1 / 62 + 1 / 61, 12);
    expect(fused[1]!.score).toBeCloseTo(1 / 61, 12);
  });

  it('한쪽 목록에만 결과가 있으면 그 순서 그대로, 점수는 1/(60+순위)', () => {
    const fused = rrfFuse([[h(7), h(8), h(9)], []], 4);
    expect(ids(fused)).toEqual([7, 8, 9]);
    expect(fused.map((x) => x.score)).toEqual([1 / 61, 1 / 62, 1 / 63]);
  });

  it('목록이 다 비면 빈 결과', () => {
    expect(rrfFuse([[], []], 4)).toEqual([]);
    expect(rrfFuse([], 4)).toEqual([]);
  });

  it('상위 k 개로 자른다', () => {
    const vector = [h(1), h(2), h(3), h(4), h(5)];
    const keyword = [h(6), h(7), h(8)];
    expect(rrfFuse([vector, keyword], 3)).toHaveLength(3);
    expect(rrfFuse([vector, keyword], 0)).toEqual([]);
  });

  it('동점이면 먼저 들어온 순서 (벡터 1위 → 키워드 1위 → 벡터 2위 → 키워드 2위)', () => {
    const fused = rrfFuse([[h(1), h(2)], [h(3), h(4)]], 4);
    expect(ids(fused)).toEqual([1, 3, 2, 4]);
  });

  it('rrfK 를 바꾸면 점수도 바뀐다, 결과는 처음 나온 hit 의 복사본 (입력은 그대로)', () => {
    const first = h(1, 0.9);
    const fused = rrfFuse([[first], [h(1, 0.01)]], 1, 10);
    expect(fused).toEqual([{ chunkId: 1, title: '조각1', score: 1 / 11 + 1 / 11 }]);
    expect(first.score).toBe(0.9);
  });
});
