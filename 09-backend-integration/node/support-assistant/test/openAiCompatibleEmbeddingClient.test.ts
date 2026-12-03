import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import { EmbeddingDimensionError, EmbeddingServerError, EmbeddingUnavailableError } from '../src/ai/errors';
import { OpenAiCompatibleEmbeddingClient } from '../src/ai/local/openAiCompatibleEmbeddingClient';

/** step06: 임베딩 클라이언트를 가짜 HTTP 서버로 (Ollama 없이). 요청 모양, 차원 검사, 장애 → 503 용 에러 */
let server: Server | undefined;

afterEach(async () => {
  server?.closeAllConnections();
  await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
  server = undefined;
});

/** 가짜 서버: 받은 요청을 기록하고, 입력 문장마다 dims 차원 벡터를 돌려준다 */
function listen(dims: number, received: unknown[] = []): Promise<string> {
  server = createServer((req, res) => {
    let body = '';
    req.on('data', (c) => (body += c));
    req.on('end', () => {
      const json = JSON.parse(body) as { input: string[] };
      received.push({ url: req.url, ...json });
      res.writeHead(200, { 'Content-Type': 'application/json' });
      // 일부러 역순으로 → index 로 다시 정렬하는지
      const data = json.input.map((_, i) => ({ index: i, embedding: Array.from({ length: dims }, () => i) })).reverse();
      res.end(JSON.stringify({ object: 'list', model: 'fake', data }));
    });
  });
  return new Promise((resolve) => {
    server!.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${(server!.address() as AddressInfo).port}/v1`));
  });
}

function client(baseUrl: string, dims = 4, timeoutMs = 5_000) {
  return new OpenAiCompatibleEmbeddingClient({ baseUrl, apiKey: '', model: 'bge-m3', dims, timeoutMs });
}

describe('OpenAiCompatibleEmbeddingClient (step06)', () => {
  it('여러 문장을 한 번에 POST /embeddings, 결과는 입력 순서', async () => {
    const received: unknown[] = [];
    const vectors = await client(await listen(4, received)).embed(['환불', '배송', '계정']);
    expect(received).toEqual([{ url: '/v1/embeddings', model: 'bge-m3', input: ['환불', '배송', '계정'] }]);
    expect(vectors).toEqual([[0, 0, 0, 0], [1, 1, 1, 1], [2, 2, 2, 2]]);
  });

  it('응답 차원 ≠ 설정 dims → 즉시 EmbeddingDimensionError (모델을 바꿨는데 테이블은 1024 인 사고)', async () => {
    const baseUrl = await listen(768);
    const err = await client(baseUrl, 1024).embed(['환불']).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(EmbeddingDimensionError);
    expect(err).toBeInstanceOf(EmbeddingServerError); // → 502
    expect((err as Error).message).toContain('설정 1024, 응답 768');
  });

  it('서버 다운(연결 거부 ECONNREFUSED) → EmbeddingUnavailableError (503)', async () => {
    // 포트 1 은 쓰지 않는다: fetch 표준의 "막힌 포트" 라 연결을 시도하지도 않고 'bad port' 로 실패한다 (실측).
    // 빈 포트를 하나 얻어서 닫은 뒤 그 포트로 → 진짜 ECONNREFUSED
    const probe = createServer();
    const port = await new Promise<number>((resolve) => probe.listen(0, '127.0.0.1', () => resolve((probe.address() as AddressInfo).port)));
    await new Promise((r) => probe.close(r));
    const err = await client(`http://127.0.0.1:${port}/v1`).embed(['환불']).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(EmbeddingUnavailableError);
    expect((err as Error).message).toContain('ECONNREFUSED');
  });

  it('응답이 안 오면 timeoutMs 뒤 EmbeddingUnavailableError (503)', async () => {
    server = createServer(() => {
      /* 응답 안 함 */
    });
    const baseUrl = await new Promise<string>((resolve) =>
      server!.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${(server!.address() as AddressInfo).port}/v1`)),
    );
    await expect(client(baseUrl, 4, 200).embed(['환불'])).rejects.toThrow(/시간 초과/);
  });

  it('모델 없음 404 → EmbeddingServerError (502)', async () => {
    server = createServer((_req, res) => {
      res.writeHead(404, { 'Content-Type': 'application/json' });
      res.end('{"error":"model \\"bge-m3\\" not found"}');
    });
    const baseUrl = await new Promise<string>((resolve) =>
      server!.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${(server!.address() as AddressInfo).port}/v1`)),
    );
    const err = await client(baseUrl).embed(['환불']).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(EmbeddingServerError);
    expect((err as EmbeddingServerError).statusCode).toBe(404);
  });
});
