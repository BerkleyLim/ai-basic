import pg from 'pg';

import { log } from '../log';

/**
 * DB 연결 풀 하나 (= Spring 의 DataSource / HikariCP).
 *
 * 주의: pg 는 BIGINT(int8) 를 기본으로 **문자열**로 돌려준다 (JS number 는 2^53 까지만 정확해서).
 * 연습용 id 는 작으니 number 로 바꿔 쓴다. 실무에서 큰 id 를 쓰면 문자열/BigInt 로 두는 게 맞다.
 */
pg.types.setTypeParser(pg.types.builtins.INT8, (value) => Number.parseInt(value, 10));

/**
 * step04: DATE 는 **문자열 'YYYY-MM-DD' 그대로** 받는다 (= Java LocalDate, 시간대 없는 날짜).
 * pg 기본값은 DATE 를 JS Date(서버 시간대 자정)로 바꾸는데, JSON 으로 내보내면 toISOString() 이 UTC 로 옮겨서
 * 한국 시간에서는 '2026-10-03T15:00:00.000Z' — **하루 전 날짜**처럼 보인다. 날짜 계산은 orderFacts 가 문자열로 한다.
 */
pg.types.setTypeParser(pg.types.builtins.DATE, (value) => value);

export function createPool(databaseUrl: string): pg.Pool {
  const pool = new pg.Pool({
    connectionString: databaseUrl,
    max: 10, // Hikari maximumPoolSize 와 같은 뜻
    connectionTimeoutMillis: 5_000, // 풀에서 커넥션을 못 얻으면 빨리 실패
  });
  // step10 후속에서 고침 (실측): DB 가 **운영 중에** 내려가면 풀에서 놀던 커넥션이 서버로부터
  // "57P01 terminating connection" 을 받고, 풀은 그걸 'error' 이벤트로 낸다.
  // Node 에서 듣는 사람 없는 'error' 이벤트 = 처리 안 된 예외 → **프로세스가 죽는다** (Spring·Python 은 readiness 503 만).
  // 들어 주기만 하면 풀이 그 커넥션을 버리고, 다음 요청은 새 커넥션을 시도한다 (= Hikari 가 죽은 커넥션을 빼는 것).
  pool.on('error', (err) => log.warn(`db pool: 놀던 커넥션이 끊김 (${(err as { code?: string }).code ?? err.message}) — 풀에서 빼고 계속`));
  return pool;
}

/**
 * step10 후속: 이 오류가 "DB 에 닿지 못함"(→ 503 stage db) 인가, 아니면 SQL·코드 문제(→ 500) 인가.
 * pg 는 오류 클래스를 따로 안 주므로 코드·문구로 본다 (Spring 의 DataAccessResourceFailureException 자리).
 *   ECONNREFUSED·ENOTFOUND·ETIMEDOUT·ECONNRESET·EAI_AGAIN  네트워크 (Node 20 은 localhost 에서 AggregateError 로 묶어 줌)
 *   SQLSTATE 08xxx                                          연결 예외 클래스
 *   57P01·57P02·57P03                                       서버 종료·재시작 중
 *   "timeout exceeded when trying to connect"               풀 connectionTimeoutMillis(5초) 초과
 *   "Connection terminated ..."                             쓰던 연결이 끊김
 */
const NETWORK_CODES = new Set(['ECONNREFUSED', 'ENOTFOUND', 'ETIMEDOUT', 'ECONNRESET', 'EAI_AGAIN']);

export function isDbUnavailable(err: unknown): boolean {
  if (typeof err !== 'object' || err === null) return false;
  const e = err as { code?: unknown; message?: unknown; errors?: unknown };
  const code = typeof e.code === 'string' ? e.code : '';
  if (NETWORK_CODES.has(code) || code.startsWith('08') || ['57P01', '57P02', '57P03'].includes(code)) return true;
  const message = typeof e.message === 'string' ? e.message : '';
  if (/timeout exceeded when trying to connect|Connection terminated/.test(message)) return true;
  return Array.isArray(e.errors) && e.errors.some(isDbUnavailable);
}

/**
 * 짧은 쓰기 트랜잭션 (= Spring 의 TransactionTemplate.execute).
 *
 * pool.query() 는 매번 다른 커넥션을 쓸 수 있다 → 트랜잭션은 **커넥션 하나를 빌려서** BEGIN ~ COMMIT.
 * 이 안에서 LLM 을 부르지 않는다 (수십 초 동안 커넥션을 붙잡게 됨).
 */
export async function withTransaction<T>(pool: pg.Pool, work: (client: pg.PoolClient) => Promise<T>): Promise<T> {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const result = await work(client);
    await client.query('COMMIT');
    return result;
  } catch (err) {
    await client.query('ROLLBACK').catch(() => undefined); // 롤백 실패가 원래 에러를 가리지 않게
    throw err;
  } finally {
    client.release(); // 풀에 반납 (빠뜨리면 커넥션 누수)
  }
}
