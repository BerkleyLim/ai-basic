import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ApiError, createApi, describeHealth } from '../public/js/api.js';

// 가짜 fetch: 바이트 조각들을 그대로 흘려보내는 응답 (네트워크가 어디서 자를지 우리가 정한다)
function streamResponse(chunks, init = { status: 200 }) {
  const body = new ReadableStream({
    start(controller) {
      for (const c of chunks) controller.enqueue(c);
      controller.close();
    },
  });
  return new Response(body, init);
}

function apiWith(respond, calls = []) {
  return createApi({
    backend: () => 'node',
    role: () => 'admin',
    fetchImpl: async (url, init) => {
      calls.push({ url, init });
      return respond(url, init);
    },
  });
}

test('한글 한 글자(3바이트)가 조각 사이에서 잘려도 깨지지 않는다 (TextDecoder stream)', async () => {
  const bytes = new TextEncoder().encode('event: token\ndata: 배송 지연\n\nevent: done\ndata: {"model":"m"}\n\n');
  const cut = bytes.indexOf(0xeb) + 1;   // "배"(EB B0 B0) 의 첫 바이트 뒤에서 자른다
  const tokens = [];
  let done;
  await apiWith(() => streamResponse([bytes.slice(0, cut), bytes.slice(cut)])).streamDraft(1, {
    onToken: (t) => tokens.push(t),
    onDone: (d) => { done = d; },
    onError: assert.fail,
  });
  assert.deepEqual(tokens, ['배송 지연']);
  assert.deepEqual(done, { model: 'm' });
});

test('비교: 조각마다 새 디코더로 풀면 잘린 자리에 � 가 생긴다 (위 테스트가 지키는 것)', () => {
  const bytes = new TextEncoder().encode('배송');
  const broken = new TextDecoder().decode(bytes.slice(0, 1)) + new TextDecoder().decode(bytes.slice(1));
  assert.notEqual(broken, '배송');
  assert.match(broken, /�/);
});

test('스트림 요청: POST, 경로 앞에 /api/{백엔드}, 역할 헤더', async () => {
  const calls = [];
  await apiWith(() => streamResponse([]), calls).streamDraft(7, { onToken() {}, onDone() {}, onError() {} });
  assert.equal(calls[0].url, '/api/node/assistant/tickets/7/draft/stream');
  assert.equal(calls[0].init.method, 'POST');
  assert.equal(calls[0].init.headers['X-User-Role'], 'admin');
});

test('시작 전 503 → ApiError (Problem Details 의 detail·stage)', async () => {
  const problem = JSON.stringify({ title: 'Service Unavailable', status: 503, detail: '문서 검색을 할 수 없습니다', stage: 'search' });
  await assert.rejects(
    apiWith(() => new Response(problem, { status: 503 })).streamDraft(1, { onToken() {}, onDone() {}, onError() {} }),
    (e) => e instanceof ApiError && e.status === 503 && e.stage === 'search' && e.message === '문서 검색을 할 수 없습니다',
  );
});

test('시작 후 실패는 error 이벤트 (이미 200 이라 HTTP 상태로 못 알린다)', async () => {
  const bytes = new TextEncoder().encode('event: token\ndata: 안\n\nevent: error\ndata: {"message":"AI 서비스 오류입니다."}\n\n');
  let error;
  await apiWith(() => streamResponse([bytes])).streamDraft(1, { onToken() {}, onDone: assert.fail, onError: (e) => { error = e; } });
  assert.deepEqual(error, { message: 'AI 서비스 오류입니다.' });
});

test('nginx 502 HTML 같은 JSON 아닌 본문도 ApiError 로 (앞부분만)', async () => {
  await assert.rejects(
    apiWith(() => new Response('<html>502 Bad Gateway</html>', { status: 502 })).tickets(),
    (e) => e instanceof ApiError && e.status === 502 && e.message.includes('502 Bad Gateway'),
  );
});

test('health 는 503 이어도 던지지 않고 checks 를 돌려준다', async () => {
  const body = JSON.stringify({ status: 'DOWN', checks: { embedding: 'down (connection refused)' } });
  const h = await apiWith(() => new Response(body, { status: 503 })).health();
  assert.equal(h.ok, false);
  assert.equal(h.body.checks.embedding, 'down (connection refused)');
});

// step10 실측: 입력 검증 오류만은 세 백엔드 모양이 다르다 (실제 응답 그대로)
test('검증 오류 메시지 — Node · Python · Spring 실제 응답 모양 셋 다', async () => {
  const { errorMessage } = await import('../public/js/api.js');
  assert.equal(errorMessage(400, {
    type: 'about:blank', title: 'Bad Request', status: 400, detail: 'Invalid request content.',
    errors: [{ field: 'customerName', message: '공백일 수 없습니다' }],
  }), 'customerName: 공백일 수 없습니다');
  assert.equal(errorMessage(422, {
    detail: [{ type: 'value_error', loc: ['body', 'customerName'], msg: 'Value error, 공백일 수 없습니다', input: '' }],
  }), 'customerName: Value error, 공백일 수 없습니다');
  assert.equal(errorMessage(400, { timestamp: '2026-12-03T17:52:45.168Z', status: 400, error: 'Bad Request', path: '/tickets' }),
    'Bad Request (HTTP 400)');
  assert.equal(errorMessage(404, { title: 'Not Found', status: 404, detail: '문의를 찾을 수 없습니다. id=9' }), '문의를 찾을 수 없습니다. id=9');
  assert.equal(errorMessage(500, null), 'HTTP 500');
});

test('헬스 배지: 200 + degraded 는 노란 "기능 저하", 503 은 빨강 (step10: 503 은 db 만)', () => {
  assert.deepEqual(describeHealth(true, { status: 'UP', checks: { db: 'ok (chunks=17)' }, degraded: [] }),
    { label: '준비됨', level: 'ok', detail: 'db: ok (chunks=17)' });
  const warn = describeHealth(true, { status: 'UP', checks: { db: 'ok', llm: 'down: timeout' }, degraded: ['llm'] });
  assert.equal(warn.label, '기능 저하: llm');
  assert.equal(warn.level, 'warn');
  assert.equal(describeHealth(false, { status: 'DOWN', checks: { db: 'down: ECONNREFUSED' }, degraded: [] }).level, 'down');
  assert.equal(describeHealth(false, { detail: '<html>502' }).level, 'down');   // 프록시 502 (앱 꺼짐)
});
