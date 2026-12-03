// SSE 파서 테스트 묶음 — 완성본(test/sse.test.js)과 연습장(practice/sse.test.js)이 같은 경우를 돌린다.
import assert from 'node:assert/strict';
import { test } from 'node:test';

export function sseCases(createSseParser) {
  const collect = (chunks) => {
    const events = [];
    const p = createSseParser((e) => events.push(e));
    for (const c of chunks) p.push(c);
    p.end();
    return events;
  };

  test('이벤트 이름과 data — 빈 줄에서 하나가 끝난다', () => {
    assert.deepEqual(collect(['event: token\ndata: 안녕\n\nevent: done\ndata: {"a":1}\n\n']), [
      { event: 'token', data: '안녕' },
      { event: 'done', data: '{"a":1}' },
    ]);
  });

  test('event 줄이 없으면 이름은 message', () => {
    assert.deepEqual(collect(['data: x\n\n']), [{ event: 'message', data: 'x' }]);
  });

  test('data 줄 여러 개는 \\n 으로 잇는다 (줄바꿈이 든 토큰)', () => {
    assert.deepEqual(collect(['event: token\ndata: 첫 줄\ndata: 둘째 줄\n\n']), [{ event: 'token', data: '첫 줄\n둘째 줄' }]);
  });

  test('콜론 뒤 공백은 한 칸만 지운다 — 앞 공백이 있는 토큰이 산다', () => {
    assert.deepEqual(collect(['data:  김민수\n\n', 'data:붙임\n\n']), [
      { event: 'message', data: ' 김민수' },
      { event: 'message', data: '붙임' },
    ]);
  });

  test('네트워크 조각이 줄 중간·이벤트 중간에서 잘려도 같은 결과', () => {
    const whole = 'event: token\ndata: 배송\n\nevent: token\ndata: 지연\n\n';
    const expected = collect([whole]);
    for (let i = 1; i < whole.length; i++) {
      assert.deepEqual(collect([whole.slice(0, i), whole.slice(i)]), expected, `잘린 위치 ${i}`);
    }
  });

  test('\\r\\n 줄 끝, 그리고 \\r 과 \\n 사이에서 잘려도 이벤트가 쪼개지지 않는다', () => {
    assert.deepEqual(collect(['event: token\r\ndata: a\r', '\n\r\n']), [{ event: 'token', data: 'a' }]);
  });

  test('주석(:) 은 무시, data 없는 이벤트는 버린다', () => {
    assert.deepEqual(collect([': keep-alive\n\nevent: ping\n\ndata: y\n\n']), [{ event: 'message', data: 'y' }]);
  });

  test('빈 줄 없이 끝난 마지막 이벤트는 전달하지 않는다', () => {
    assert.deepEqual(collect(['data: 완료\n\ndata: 잘림']), [{ event: 'message', data: '완료' }]);
  });

  test('빈 data 도 이벤트다 (토큰이 빈 문자열)', () => {
    assert.deepEqual(collect(['event: token\ndata:\n\n']), [{ event: 'token', data: '' }]);
  });
}
