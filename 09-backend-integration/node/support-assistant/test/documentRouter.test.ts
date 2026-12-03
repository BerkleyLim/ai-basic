import type { Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import type pg from 'pg';
import type { EmbeddingClient } from '../src/ai/embeddingClient';
import { EmbeddingUnavailableError } from '../src/ai/errors';
import type { LlmClient } from '../src/ai/llmClient';
import { createApp } from '../src/app';

/**
 * step06 API: 검증 실패 400, 임베딩 장애 503 + stage. 진짜 Express 앱을 0번 포트로 띄워 fetch (DB·Ollama 없이).
 * pool 은 쓰이면 안 된다 → 부르면 실패하는 가짜.
 */
let server: Server | undefined;
afterEach(async () => {
  await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
  server = undefined;
});

async function start(embed: EmbeddingClient['embed']): Promise<string> {
  const pool = {
    connect: async () => {
      throw new Error('DB 를 쓰면 안 되는 테스트');
    },
    query: async () => {
      throw new Error('DB 를 쓰면 안 되는 테스트');
    },
  } as unknown as pg.Pool;
  const llm = {} as LlmClient;
  const app = createApp(pool, llm, { model: 'bge-m3', dims: 1024, embed });
  server = app.listen(0);
  await new Promise((r) => server!.once('listening', r));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}

const post = (base: string, body: unknown) =>
  fetch(`${base}/documents`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

const VALID = { title: '배송 안내', accessRole: 'agent', sourceUri: 'docs/shipping_policy.md', body: '## 1. 배송 기간\n2~3일' };

describe('POST /documents (step06)', () => {
  it('accessRole 이 agent|admin 아니면 400, 임베딩도 안 부른다', async () => {
    let called = false;
    const base = await start(async () => {
      called = true;
      return [];
    });
    const res = await post(base, { ...VALID, accessRole: 'customer' });
    expect(res.status).toBe(400);
    expect(((await res.json()) as { errors: { field: string }[] }).errors.map((e) => e.field)).toEqual(['accessRole']);
    expect(called).toBe(false);
  });

  it('body 가 비면 400', async () => {
    const base = await start(async () => []);
    const res = await post(base, { ...VALID, body: '   ' });
    expect(res.status).toBe(400);
    expect(((await res.json()) as { errors: { field: string }[] }).errors.map((e) => e.field)).toEqual(['body']);
  });

  it('임베딩 서버 다운 → 503 + stage "embedding" (DB 는 안 건드림)', async () => {
    const base = await start(async () => {
      throw new EmbeddingUnavailableError('임베딩 서버 연결 실패: http://127.0.0.1:1/v1 (ECONNREFUSED)');
    });
    const res = await post(base, VALID);
    expect(res.status).toBe(503);
    expect(await res.json()).toMatchObject({ status: 503, stage: 'embedding', instance: '/documents' });
  });
});
