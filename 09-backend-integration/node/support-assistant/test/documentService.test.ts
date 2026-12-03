import { describe, expect, it } from 'vitest';
import type { EmbeddingClient } from '../src/ai/embeddingClient';
import { EmbeddingUnavailableError } from '../src/ai/errors';
import type pg from 'pg';
import type { DocumentRepository } from '../src/rag/documentRepository';
import { DocumentService } from '../src/rag/documentService';

/**
 * step06 등록 순서: 청킹 → 임베딩(트랜잭션 밖) → 짧은 트랜잭션. DB·Ollama 없이 가짜로.
 * 가짜 pool 은 connect/BEGIN/COMMIT 을 기록 → "임베딩 중에는 커넥션을 빌리지 않았다" 를 순서로 확인한다.
 */
const DOC = { title: '환불 및 반품 규정', accessRole: 'agent', sourceUri: 'docs/refund_policy.md', body: '## 1. 기간\n7일 이내\n## 2. 방법\n마이페이지' };

function setup(embed: EmbeddingClient['embed']) {
  const events: string[] = [];
  const client = {
    query: async (sql: string) => {
      events.push(sql);
      return { rows: [] };
    },
    release: () => events.push('release'),
  };
  const pool = {
    connect: async () => {
      events.push('connect');
      return client;
    },
  } as unknown as pg.Pool;
  const embeddingClient: EmbeddingClient = {
    model: 'bge-m3',
    dims: 2,
    embed: async (texts) => {
      events.push(`embed ${texts.length}`);
      return embed(texts);
    },
  };
  const repository = {
    replace: async (_c: unknown, doc: typeof DOC, chunks: unknown[], vectors: number[][], model: string) => {
      events.push(`replace ${chunks.length} vectors=${vectors.length} model=${model}`);
      return { id: 1, title: doc.title, accessRole: doc.accessRole, sourceUri: doc.sourceUri, chunkCount: chunks.length, embeddingModel: model };
    },
  } as unknown as DocumentRepository;
  return { service: new DocumentService(pool, embeddingClient, repository, async () => [DOC]), events };
}

describe('DocumentService (step06)', () => {
  it('임베딩이 끝난 뒤에 커넥션을 빌리고 BEGIN → replace → COMMIT', async () => {
    const { service, events } = setup(async (texts) => texts.map(() => [0.1, 0.2]));
    const saved = await service.ingest(DOC);
    expect(saved).toMatchObject({ chunkCount: 2, embeddingModel: 'bge-m3' });
    expect(events).toEqual(['embed 2', 'connect', 'BEGIN', 'replace 2 vectors=2 model=bge-m3', 'COMMIT', 'release']);
  });

  it('임베딩이 실패하면 DB 에 손대지 않는다 (커넥션도 안 빌림 → 이전 버전 유지)', async () => {
    const { service, events } = setup(async () => {
      throw new EmbeddingUnavailableError('임베딩 서버 연결 실패');
    });
    await expect(service.ingest(DOC)).rejects.toBeInstanceOf(EmbeddingUnavailableError);
    expect(events).toEqual(['embed 2']);
  });

  it('샘플 등록은 로더가 준 문서마다 ingest', async () => {
    const { service } = setup(async (texts) => texts.map(() => [0, 0]));
    expect(await service.ingestSamples()).toEqual([
      { id: 1, title: DOC.title, accessRole: 'agent', sourceUri: DOC.sourceUri, chunkCount: 2, embeddingModel: 'bge-m3' },
    ]);
  });
});
