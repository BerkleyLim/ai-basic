import express from 'express';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { errorHandler } from '../src/common/errorHandler';
import { createPool, isDbUnavailable } from '../src/db/pool';

/**
 * step10 후속: 운영 중 DB 장애 → 503 + stage "db" (세 언어 같은 모양).
 * 컨테이너 실측에서 GET /tickets 가 Node 500, Python text/plain 500, Spring 36초 뒤 500 이었다.
 */
describe('isDbUnavailable', () => {
  it('연결 계열 오류만 true', () => {
    expect(isDbUnavailable(Object.assign(new Error('x'), { code: 'ECONNREFUSED' }))).toBe(true);
    expect(isDbUnavailable(Object.assign(new Error('x'), { code: 'ENOTFOUND' }))).toBe(true);
    expect(isDbUnavailable(Object.assign(new Error('terminating connection'), { code: '57P01' }))).toBe(true);
    expect(isDbUnavailable(Object.assign(new Error('x'), { code: '08006' }))).toBe(true);
    expect(isDbUnavailable(new Error('timeout exceeded when trying to connect'))).toBe(true);
    // Node 20 은 localhost(::1, 127.0.0.1) 둘 다 거부되면 AggregateError 로 묶는다
    expect(isDbUnavailable(new AggregateError([Object.assign(new Error('a'), { code: 'ECONNREFUSED' })], ''))).toBe(true);

    expect(isDbUnavailable(Object.assign(new Error('syntax error'), { code: '42601' }))).toBe(false); // SQL 버그 → 500
    expect(isDbUnavailable(Object.assign(new Error('dup'), { code: '23505' }))).toBe(false);
    expect(isDbUnavailable(new Error('그냥 버그'))).toBe(false);
    expect(isDbUnavailable(null)).toBe(false);
  });

  it('실제 pg 풀: 닫힌 포트에 붙으면 true', async () => {
    const pool = createPool('postgres://ai:ai@127.0.0.1:1/none');
    const err = await pool.query('select 1').catch((e: unknown) => e);
    await pool.end();
    expect(isDbUnavailable(err)).toBe(true);
  });
});

describe('errorHandler', () => {
  let base = '';
  let close: () => void = () => undefined;

  beforeAll(async () => {
    const app = express();
    app.get('/db-down', () => {
      throw Object.assign(new Error('connect ECONNREFUSED 127.0.0.1:5433'), { code: 'ECONNREFUSED' });
    });
    app.get('/sql-bug', () => {
      throw Object.assign(new Error('syntax error at or near "selec"'), { code: '42601' });
    });
    app.use(errorHandler);
    const server = app.listen(0);
    await new Promise((r) => server.once('listening', r));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    close = () => server.close();
  });
  afterAll(() => close());

  it('DB 연결 실패 → 503 + stage db, 내부 원인은 응답에 없음', async () => {
    const res = await fetch(`${base}/db-down`);
    expect(res.status).toBe(503);
    expect(res.headers.get('content-type')).toContain('application/problem+json');
    const body = (await res.json()) as { stage?: string; detail: string };
    expect(body.stage).toBe('db');
    expect(body.detail).toContain('DB');
    expect(JSON.stringify(body)).not.toContain('5433');
  });

  it('SQL 오류는 그대로 500', async () => {
    const res = await fetch(`${base}/sql-bug`);
    expect(res.status).toBe(500);
    expect(((await res.json()) as { stage?: string }).stage).toBeUndefined();
  });
});
