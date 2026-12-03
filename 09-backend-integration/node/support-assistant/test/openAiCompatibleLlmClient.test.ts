import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import { LlmCancelledError, LlmServerError, LlmUnavailableError } from '../src/ai/errors';
import { OpenAiCompatibleLlmClient } from '../src/ai/local/openAiCompatibleLlmClient';

/**
 * step01b·02: LLM 없이 가짜 HTTP 서버로 클라이언트의 "운영 동작" 을 확인한다.
 *   - 스트리밍: 네트워크 조각이 줄 중간·한글 글자 중간에서 잘려도 올바르게 이어 붙이는가
 *   - 에러 매핑: 서버 다운 → 503 용 에러, 4xx → 502 용 에러
 */
let server: Server | undefined;

afterEach(async () => {
  server?.closeAllConnections();
  await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
  server = undefined;
});

function listen(handler: Parameters<typeof createServer>[1]): Promise<string> {
  server = createServer(handler);
  return new Promise((resolve) => {
    server!.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${(server!.address() as AddressInfo).port}/v1`));
  });
}

function client(baseUrl: string, timeoutMs = 5_000) {
  return new OpenAiCompatibleLlmClient({ baseUrl, apiKey: '', model: 'fake', maxTokens: 100, timeoutMs });
}

describe('OpenAiCompatibleLlmClient', () => {
  it('스트리밍: 조각 경계가 줄·글자 중간이어도 이어 붙인다', async () => {
    const sse =
      'data: {"choices":[{"delta":{"content":"환불은 "}}]}\n\n' +
      'data: {"choices":[{"delta":{"content":"7일 이내"}}]}\n\n' +
      ': ping\n\n' +
      'data: {"choices":[{"delta":{"content":"입니다."},"finish_reason":"stop"}]}\n\n' +
      'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":5}}\n\n' +
      'data: [DONE]\n\n';
    const bytes = Buffer.from(sse, 'utf8');
    const baseUrl = await listen(async (_req, res) => {
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      // 7바이트씩 끊어서 보낸다 → 한글(3바이트) 이 조각 사이에 걸친다
      for (let i = 0; i < bytes.length; i += 7) {
        res.write(bytes.subarray(i, i + 7));
        await new Promise((r) => setTimeout(r, 1));
      }
      res.end();
    });

    const tokens: string[] = [];
    const result = await client(baseUrl).stream({ system: 's', userMessage: 'u' }, (t) => tokens.push(t));

    expect(tokens).toEqual(['환불은 ', '7일 이내', '입니다.']);
    expect(result).toMatchObject({ text: '환불은 7일 이내입니다.', finishReason: 'STOP', inputTokens: 12, outputTokens: 5 });
  });

  it('일반 호출: finish_reason length → LENGTH, 요청에 response_format 을 싣는다', async () => {
    let received: Record<string, unknown> = {};
    const baseUrl = await listen((req, res) => {
      let body = '';
      req.on('data', (c) => (body += c));
      req.on('end', () => {
        received = JSON.parse(body);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ model: 'fake', choices: [{ message: { content: '{"a":1}' }, finish_reason: 'length' }], usage: { prompt_tokens: 3, completion_tokens: 100 } }));
      });
    });

    const result = await client(baseUrl).generate({ system: 's', userMessage: 'u', jsonSchema: { type: 'object' } });

    expect(result.finishReason).toBe('LENGTH');
    expect(received.response_format).toEqual({ type: 'json_schema', json_schema: { name: 'result', strict: true, schema: { type: 'object' } } });
  });

  it('서버가 4xx/5xx → LlmServerError (502)', async () => {
    const baseUrl = await listen((_req, res) => {
      res.writeHead(404, { 'Content-Type': 'application/json' });
      res.end('{"error":"model not found"}');
    });
    await expect(client(baseUrl).generate({ system: 's', userMessage: 'u' })).rejects.toBeInstanceOf(LlmServerError);
  });

  it('서버 다운(연결 거부) → LlmUnavailableError (503)', async () => {
    // 포트 1 은 쓰지 않는다: fetch 표준의 "막힌 포트" 라 연결을 시도하지도 않고 'bad port' 로 실패한다 (step06 에서 발견).
    // 빈 포트를 하나 얻어서 닫은 뒤 그 포트로 → 진짜 연결 거부
    const probe = createServer();
    const port = await new Promise<number>((resolve) => probe.listen(0, '127.0.0.1', () => resolve((probe.address() as AddressInfo).port)));
    await new Promise((r) => probe.close(r));
    const err = await client(`http://127.0.0.1:${port}/v1`).generate({ system: 's', userMessage: 'u' }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(LlmUnavailableError);
    expect((err as Error).message).toContain('ECONNREFUSED');
  });

  it('응답이 안 오면 timeoutMs 뒤 LlmUnavailableError (503)', async () => {
    const baseUrl = await listen(() => {
      /* 아무 응답도 안 함 */
    });
    await expect(client(baseUrl, 200).generate({ system: 's', userMessage: 'u' })).rejects.toThrow(/시간 초과/);
  });

  it('스트리밍이 중간에 멈추면 조각 사이 timeoutMs 뒤 LlmUnavailableError (503)', async () => {
    const baseUrl = await listen((_req, res) => {
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.write('data: {"choices":[{"delta":{"content":"안녕"}}]}\n\n'); // 한 조각 보내고 멈춤
    });
    const tokens: string[] = [];
    await expect(client(baseUrl, 300).stream({ system: 's', userMessage: 'u' }, (t) => tokens.push(t))).rejects.toBeInstanceOf(
      LlmUnavailableError,
    );
    expect(tokens).toEqual(['안녕']);
  });

  it('호출한 쪽이 abort 하면 LlmCancelledError (클라이언트 연결 끊김)', async () => {
    const baseUrl = await listen((_req, res) => {
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.write('data: {"choices":[{"delta":{"content":"안녕"}}]}\n\n');
    });
    const cancel = new AbortController();
    const pending = client(baseUrl).stream({ system: 's', userMessage: 'u' }, () => cancel.abort(), cancel.signal);
    await expect(pending).rejects.toBeInstanceOf(LlmCancelledError);
  });
});
