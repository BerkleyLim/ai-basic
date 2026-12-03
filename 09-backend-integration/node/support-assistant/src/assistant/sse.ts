import type { Response } from 'express';

/**
 * SSE(Server-Sent Events) 쓰기 도우미 (= Spring 의 SseEmitter).
 *
 * SSE 형식: 이벤트 하나 = "event: 이름" + "data: 내용" 줄들 + 빈 줄.
 * 내용에 줄바꿈이 있으면 줄마다 "data: " 를 붙여야 한다 (브라우저 EventSource 가 \n 으로 다시 이어 붙임).
 * LLM 초안은 줄바꿈이 많아서 이걸 빠뜨리면 화면에서 문단이 사라진다.
 */
export function openSse(res: Response): void {
  res.status(200);
  res.setHeader('Content-Type', 'text/event-stream; charset=utf-8');
  res.setHeader('Cache-Control', 'no-cache');
  res.setHeader('Connection', 'keep-alive');
  res.setHeader('X-Accel-Buffering', 'no'); // nginx 뒤에 둘 때 버퍼링 끄기
  res.flushHeaders(); // 헤더를 바로 보낸다 → 이때부터 HTTP 상태는 200 으로 확정
}

export function sendEvent(res: Response, event: string, data: unknown): void {
  const text = typeof data === 'string' ? data : JSON.stringify(data);
  const dataLines = text
    .split('\n')
    .map((line) => `data: ${line}`)
    .join('\n');
  res.write(`event: ${event}\n${dataLines}\n\n`);
}
