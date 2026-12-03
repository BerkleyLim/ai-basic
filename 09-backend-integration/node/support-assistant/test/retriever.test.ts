import type pg from 'pg';
import { describe, expect, it } from 'vitest';
import type { EmbeddingClient } from '../src/ai/embeddingClient';
import { EmbeddingUnavailableError } from '../src/ai/errors';
import { keywordWords, Retriever, rrfFuse, SearchUnavailableError, type SearchHit } from '../src/rag/retriever';

/**
 * step07 검색기: 단어 뽑기·RRF (순수 함수) + Retriever 가 SQL 에 무엇을 넘기는지 (가짜 pool, DB·Ollama 없이).
 * 실제 DB 에서 권한 필터를 확인하는 테스트는 retrieverDb.test.ts.
 */
const hit = (chunkId: number, title = `문서${chunkId}`, score = 0.5): SearchHit => ({
  chunkId,
  documentId: chunkId,
  title,
  accessRole: 'agent',
  section: `섹션${chunkId}`,
  sourceUri: `docs/${chunkId}.md`,
  content: `[${title}]`,
  score,
});

describe('keywordWords (step07)', () => {
  it('Python keyword_search 와 같은 단어: 양끝 ?.!,~ 제거, 2글자 이상, 하이픈 뺀 뒤 글자/숫자만', () => {
    // 기대값 = python3 으로 같은 문장을 돌린 결과
    const q = '환불 문의 주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요? 배송 지연 a e-mail -- ~!? 1,000원 (괄호)';
    expect(keywordWords(q)).toEqual(['환불', '문의', '주문한', '10일', '됐는데', '아직', '상품을', '받았어요', '환불', '가능한가요', '배송', '지연', 'e-mail']);
  });

  it('쓸 단어가 없으면 빈 목록', () => {
    expect(keywordWords('  ? ! 지 a  ')).toEqual([]);
  });
});

describe('rrfFuse (step07)', () => {
  it('두 목록 모두에 있는 조각이 위로, score = Σ 1/(60 + 순위)', () => {
    const fused = rrfFuse([[hit(1), hit(2)], [hit(3), hit(2)]], 4);
    expect(fused.map((h) => h.chunkId)).toEqual([2, 1, 3]);
    expect(fused[0]!.score).toBeCloseTo(1 / 62 + 1 / 62, 12);
    expect(fused[1]!.score).toBeCloseTo(1 / 61, 12);
  });

  it('동점이면 먼저 들어온 순서 (벡터 1위 → 키워드 1위), k 로 자른다', () => {
    expect(rrfFuse([[hit(1), hit(2)], [hit(3), hit(4)]], 3).map((h) => h.chunkId)).toEqual([1, 3, 2]);
  });

  it('빈 목록이면 빈 결과, 원래 hit 는 바꾸지 않는다', () => {
    const original = hit(1, '원본', 0.9);
    expect(rrfFuse([[], []], 4)).toEqual([]);
    expect(rrfFuse([[original], []], 4)[0]).toMatchObject({ chunkId: 1, title: '원본', score: 1 / 61 });
    expect(original.score).toBe(0.9);
  });
});

/** 가짜 pool: 받은 SQL·파라미터를 기록하고, 벡터 SQL 이면 vectorRows, 키워드 SQL 이면 keywordRows */
function setup(vectorRows: SearchHit[], keywordRows: SearchHit[], embed?: EmbeddingClient['embed']) {
  const calls: { sql: string; params: unknown[] }[] = [];
  let embedCount = 0;
  const pool = {
    query: async (sql: string, params: unknown[]) => {
      calls.push({ sql, params });
      return { rows: (sql.includes('to_tsquery') ? keywordRows : vectorRows).map((r) => ({ ...r, score: String(r.score) })) };
    },
  } as unknown as pg.Pool;
  const embeddingClient: EmbeddingClient = {
    model: 'bge-m3',
    dims: 3,
    embed:
      embed ??
      (async (texts) => {
        embedCount += texts.length;
        return texts.map(() => [0.1, 0.2, 0.3]);
      }),
  };
  return { retriever: new Retriever(pool, embeddingClient), calls, embedCount: () => embedCount };
}

describe('Retriever (step07, 가짜 pool)', () => {
  it('하이브리드: 임베딩 1번, 벡터·키워드 각각 k*2, 권한·tsquery 는 파라미터로 (SQL 에 이어 붙이지 않음)', async () => {
    const { retriever, calls, embedCount } = setup([hit(1), hit(2)], [hit(2), hit(5)]);
    const hits = await retriever.hybridSearch("환불은 언제? '); DROP TABLE x; --", ['agent'], 4);

    expect(embedCount()).toBe(1);
    expect(hits.map((h) => h.chunkId)).toEqual([2, 1, 5]);
    expect(typeof hits[0]!.score).toBe('number');

    const [vector, keyword] = calls;
    expect(vector!.sql).toContain('d.access_role = ANY($2::text[])');
    expect(vector!.params).toEqual(['[0.1,0.2,0.3]', ['agent'], 8]);
    expect(keyword!.sql).toContain("to_tsquery('simple', $1)");
    expect(keyword!.sql).toContain('d.access_role = ANY($2::text[])');
    expect(keyword!.sql).not.toContain('환불');
    // 따옴표·세미콜론이 든 단어는 걸러지고, 남은 단어도 값으로만 넘어간다 (DROP 은 그냥 검색 단어)
    expect(keyword!.params).toEqual(['환불은 | 언제 | DROP | TABLE', ['agent'], 8]);
  });

  it('키워드 단어가 없으면 키워드 SQL 을 부르지 않는다 (빈 tsquery 는 오류)', async () => {
    const { retriever, calls } = setup([hit(1)], []);
    expect((await retriever.hybridSearch('? !', ['agent'], 2)).map((h) => h.chunkId)).toEqual([1]);
    expect(calls).toHaveLength(1);
  });

  it('임베딩 서버 다운 → SearchUnavailableError (503 stage search), DB 는 안 부른다', async () => {
    const { retriever, calls } = setup([], [], async () => {
      throw new EmbeddingUnavailableError('임베딩 서버 연결 실패 (ECONNREFUSED)');
    });
    const err = await retriever.hybridSearch('환불', ['agent']).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(SearchUnavailableError);
    expect((err as Error).message).toContain('ECONNREFUSED');
    expect((err as Error).cause).toBeInstanceOf(EmbeddingUnavailableError);
    expect(calls).toEqual([]);
  });

  it('step08: 벡터 목록에 있던 조각에만 similarity(벡터 유사도)를 붙인다 — RRF 점수와 따로', async () => {
    const { retriever } = setup([hit(1, 'v1', 0.71), hit(2, 'v2', 0.64)], [hit(2, 'v2', 0.06), hit(5, 'k5', 0.03)]);
    const hits = await retriever.hybridSearch('환불 기간', ['agent'], 4);
    expect(hits.map((h) => [h.chunkId, h.similarity])).toEqual([
      [2, 0.64],
      [1, 0.71],
      [5, undefined],
    ]);
  });

  it('step08: bestSimilarity = 벡터 검색 k=1 의 점수 (없으면 0)', async () => {
    const { retriever, calls } = setup([hit(3, 'v3', 0.42)], []);
    expect(await retriever.bestSimilarity('주식', ['agent'])).toBe(0.42);
    expect(calls[0]!.params).toEqual(['[0.1,0.2,0.3]', ['agent'], 1]);
    expect(await setup([], []).retriever.bestSimilarity('주식', ['agent'])).toBe(0);
  });
});
