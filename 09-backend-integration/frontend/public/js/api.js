// 백엔드 API 호출 (Spring 의 RestClient / FeignClient 자리).
//
// 세 백엔드(Spring·Node·Python)가 **같은 API 계약**(경로·JSON 필드·SSE 이벤트·Problem Details)을 지켜서
// 화면은 주소 앞부분(/api/spring | /api/node | /api/python)만 바꾼다. 화면은 어느 언어인지 모른다.
// 주소는 같은 출처(nginx 리버스 프록시) → CORS 설정이 필요 없다 (nginx/default.conf.template).

import { createSseParser } from './sse.js';

/** 4xx·5xx 응답. 업무 오류(404·503)는 세 백엔드 모두 RFC 9457 Problem Details({title, status, detail, stage?}) */
export class ApiError extends Error {
  constructor(status, body) {
    super(errorMessage(status, body));
    this.status = status;
    this.stage = body?.stage ?? null;   // 503 일 때 어느 단계가 죽었나: "search" | "embedding" ...
  }
}

/**
 * 오류 본문 → 사람이 읽을 한 줄.
 * step10 에서 화면을 붙이며 **입력 검증 오류만 세 백엔드 모양이 달랐다**:
 *   Node   400 Problem Details + errors: [{field, message}]
 *   Python 422 FastAPI 기본: detail 이 문자열이 아니라 [{loc, msg}] 배열
 *   Spring 400 Boot 기본 오류 JSON {timestamp, status, error, path} — detail 이 없다 (@Valid 실패가 우리 핸들러를 안 거침)
 * → 세 백엔드를 Node 모양(400 + errors[])으로 맞췄다. 그래도 화면은 옛 모양·프록시 HTML 오류까지 읽는다
 *   (백엔드 버전이 섞여 배포되는 동안에도 화면이 깨지지 않게 — 받는 쪽은 너그럽게).
 */
export function errorMessage(status, body) {
  if (Array.isArray(body?.errors) && body.errors.length) {
    return body.errors.map((e) => (e.field ? `${e.field}: ${e.message}` : e.message)).join(', ');
  }
  if (Array.isArray(body?.detail)) {
    return body.detail.map((e) => `${(e.loc ?? []).filter((p) => p !== 'body').join('.')}: ${e.msg}`).join(', ');
  }
  if (typeof body?.detail === 'string') return body.detail;
  if (typeof body?.message === 'string') return body.message;
  if (typeof body?.error === 'string') return `${body.error} (HTTP ${status})`;
  return `HTTP ${status}`;
}

/**
 * readiness 응답 → 배지 (step10 판단: 503 은 db 만, llm·embedding down 은 200 + degraded).
 * @returns {{label: string, level: 'ok' | 'warn' | 'down', detail: string}}
 */
export function describeHealth(ok, body) {
  const checks = body?.checks ?? {};
  const detail = Object.entries(checks).map(([k, v]) => `${k}: ${v}`).join('\n');
  if (!ok) return { label: '준비 안 됨', level: 'down', detail: detail || body?.detail || '' };
  const degraded = body?.degraded ?? [];
  if (degraded.length) return { label: `기능 저하: ${degraded.join(', ')}`, level: 'warn', detail };
  return { label: '준비됨', level: 'ok', detail };
}

function parseJson(text) {
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return { detail: text.slice(0, 200) };   // nginx 502/504 는 HTML 을 준다 → 앞부분만
  }
}

/**
 * @param {{backend: () => string, role: () => string, fetchImpl?: typeof fetch}} opts
 */
export function createApi({ backend, role, fetchImpl = (...a) => fetch(...a) }) {
  const base = () => `/api/${backend()}`;
  // 연습용 권한 헤더 (step07). 운영에서는 화면이 정하지 않는다 — 로그인 토큰의 권한을 게이트웨이·백엔드가 읽는다
  const headers = (extra = {}) => ({ 'X-User-Role': role(), ...extra });

  async function request(path, { method = 'GET', body, signal } = {}) {
    const res = await fetchImpl(base() + path, {
      method,
      headers: headers(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
    const data = parseJson(await res.text());
    if (!res.ok) throw new ApiError(res.status, data);
    return data;
  }

  return {
    tickets: () => request('/tickets'),
    ticket: (id) => request(`/tickets/${id}`),
    createTicket: (body) => request('/tickets', { method: 'POST', body }),
    answer: (id, answer) => request(`/tickets/${id}/answer`, { method: 'POST', body: { answer } }),
    classify: (id) => request(`/assistant/tickets/${id}/classify`, { method: 'POST' }),
    searchDocuments: (q, k = 4) => request(`/documents/search?q=${encodeURIComponent(q)}&k=${k}`),

    /** readiness (step09). 503 도 본문(checks)이 있으니 던지지 않고 그대로 돌려준다 */
    async health() {
      const res = await fetchImpl(base() + '/health/ready', { headers: headers() });
      return { ok: res.ok, status: res.status, body: parseJson(await res.text()) };
    },

    /**
     * 초안 스트림 (step02). token 은 글자 그대로, done·error 는 JSON.
     * 시작 전 실패(404·503)는 HTTP 상태로 → ApiError. 시작 후 실패는 이미 200 이라 error 이벤트로 온다.
     * @param {number} id
     * @param {{signal?: AbortSignal, onToken: (t: string) => void, onDone: (d: object) => void, onError: (e: object) => void}} h
     */
    async streamDraft(id, { signal, onToken, onDone, onError }) {
      const res = await fetchImpl(`${base()}/assistant/tickets/${id}/draft/stream`, {
        method: 'POST',
        headers: headers({ Accept: 'text/event-stream' }),
        signal,
      });
      if (!res.ok) throw new ApiError(res.status, parseJson(await res.text()));

      const parser = createSseParser(({ event, data }) => {
        if (event === 'token') onToken(data);
        else if (event === 'done') onDone(JSON.parse(data));
        else if (event === 'error') onError(parseJson(data));
      });
      // 한글은 UTF-8 로 3바이트. 네트워크 조각이 글자 중간에서 잘릴 수 있다
      // → TextDecoder 를 하나만 두고 { stream: true } 로 "덜 온 바이트" 를 다음 조각까지 들고 있게 한다.
      //   (조각마다 new TextDecoder().decode() 를 하면 잘린 자리에 � 가 생긴다 — test/api.test.js)
      const decoder = new TextDecoder();
      const reader = res.body.getReader();
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        parser.push(decoder.decode(value, { stream: true }));
      }
      parser.push(decoder.decode());
      parser.end();
    },
  };
}
