import { describe, expect, it } from 'vitest';

import { createPool } from '../src/db/pool';

// step10 후속: DB 가 운영 중에 내려가면 놀던 커넥션의 오류가 풀의 'error' 이벤트로 온다.
// 듣는 사람이 없으면 Node 는 EventEmitter 'error' 를 던져서 프로세스가 죽는다 (컨테이너 실측: 재시작 9 → 17).
describe('createPool', () => {
  it('풀 error 이벤트를 들어서 프로세스가 죽지 않는다', async () => {
    const pool = createPool('postgres://ai:ai@127.0.0.1:1/none'); // 연결하지 않는다 (이벤트만 확인)
    expect(pool.listenerCount('error')).toBeGreaterThan(0);
    const err = Object.assign(new Error('terminating connection due to administrator command'), { code: '57P01' });
    expect(() => pool.emit('error', err)).not.toThrow();
    await pool.end();
  });
});
