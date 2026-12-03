import pg from 'pg';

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
  return new pg.Pool({
    connectionString: databaseUrl,
    max: 10, // Hikari maximumPoolSize 와 같은 뜻
    connectionTimeoutMillis: 5_000, // 풀에서 커넥션을 못 얻으면 빨리 실패
  });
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
