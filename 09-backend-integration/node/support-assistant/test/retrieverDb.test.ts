import pg from 'pg';
import { afterAll, describe, expect, it } from 'vitest';
import type { EmbeddingClient } from '../src/ai/embeddingClient';
import { Retriever } from '../src/rag/retriever';

/**
 * step07 통합 테스트: **실제 DB(:5433)** 의 support_node.document_chunk 에서 권한 필터 SQL 확인.
 * Ollama 는 안 쓴다 — 질문 벡터 대신 **내부(admin) 조각의 벡터를 그대로** 질문으로 쓴다.
 * 필터가 없으면 1위는 반드시 그 admin 조각 (거리 0). agent 로 검색하면 admin 문서가 절대 나오면 안 된다.
 *
 * DB 가 꺼져 있거나 샘플 문서가 없으면(POST /documents/sample 전) skip.
 */
const DATABASE_URL = process.env.DATABASE_URL ?? 'postgres://ai:ai@localhost:5433/ai_basic';
const pool = new pg.Pool({ connectionString: DATABASE_URL, connectionTimeoutMillis: 2_000, max: 2 });

async function adminChunk(): Promise<{ vector: number[]; content: string } | null> {
  try {
    const { rows } = await pool.query<{ embedding: string; content: string }>(
      `SELECT c.embedding::text AS embedding, c.content
         FROM support_node.document_chunk c JOIN support_node.document d ON d.id = c.document_id
        WHERE d.access_role = 'admin' ORDER BY c.id LIMIT 1`,
    );
    return rows[0] ? { vector: JSON.parse(rows[0].embedding) as number[], content: rows[0].content } : null;
  } catch {
    return null; // DB 없음 / 테이블 없음
  }
}

const admin = await adminChunk();
afterAll(() => pool.end());

describe.skipIf(admin === null)('Retriever 권한 필터 (실제 DB, step07)', () => {
  const noEmbedding: EmbeddingClient = {
    model: 'bge-m3',
    dims: 1024,
    embed: async () => [admin!.vector], // 질문 = 내부 조각 그 자체
  };
  const retriever = new Retriever(pool, noEmbedding);

  it('필터 없음(agent+admin) 이면 1위가 그 내부 조각', async () => {
    const hits = await retriever.vectorSearch(admin!.vector, ['agent', 'admin'], 3);
    expect(hits[0]).toMatchObject({ accessRole: 'admin', content: admin!.content });
    expect(hits[0]!.score).toBeCloseTo(1, 5);
  });

  it('agent 로는 벡터·키워드·하이브리드 어디에도 admin 문서가 없다', async () => {
    const vector = await retriever.vectorSearch(admin!.vector, ['agent'], 17);
    const keyword = await retriever.keywordSearch('보상 배송 지연 쿠폰 적립금 환불', ['agent'], 17);
    const hybrid = await retriever.hybridSearch('보상 배송 지연 쿠폰 적립금 환불', ['agent'], 17);
    expect(vector.length).toBeGreaterThan(0);
    for (const h of [...vector, ...keyword, ...hybrid]) expect(h.accessRole).toBe('agent');
  });
});
