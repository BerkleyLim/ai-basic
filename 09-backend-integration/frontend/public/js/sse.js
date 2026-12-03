// SSE(Server-Sent Events) 받는 쪽 파서 — step02 에서 서버가 보낸 글자를 화면이 다시 이벤트로 나눈다.
//
// 왜 브라우저 기본 EventSource 를 안 쓰나:
//   EventSource 는 GET 만, 헤더도 못 붙인다. 우리 초안 API 는 POST + X-User-Role 헤더 → fetch 로 받고 직접 나눈다.
//   (Spring 의 SseEmitter 가 "쓰는 쪽" 이면 이 파일은 "읽는 쪽". 형식은 HTML 표준 그대로)
//
// 형식 (서버 3개가 보내는 것):
//   event: token          ← 이벤트 이름 (없으면 "message")
//   data: 글자 조각        ← 여러 줄이면 data: 줄이 여러 개 → "\n" 으로 다시 잇는다
//                          ← 빈 줄 = 이벤트 하나 끝
//   "data: " 의 콜론 뒤 공백 **한 칸**은 규격상 지운다 → 서버는 앞 공백이 있는 조각(" 김민수")을 보낼 때 한 칸을 더 넣어야 한다.
//
// 주의: 네트워크 조각(chunk)은 줄·이벤트 경계와 상관없이 잘려서 온다 → 남은 꼬리를 buffer 에 들고 있다가 다음 조각과 잇는다.

/**
 * @param {(ev: {event: string, data: string}) => void} onEvent 이벤트 하나가 끝날 때마다 불린다
 * @returns {{push(text: string): void, end(): void}}
 */
export function createSseParser(onEvent) {
  let buffer = '';
  let eventName = '';
  let dataLines = [];

  function dispatch() {
    // data 줄이 하나도 없던 이벤트(이름만 있거나 주석만)는 버린다 (규격)
    if (dataLines.length > 0) {
      onEvent({ event: eventName || 'message', data: dataLines.join('\n') });
    }
    eventName = '';
    dataLines = [];
  }

  function handleLine(line) {
    if (line === '') return dispatch();          // 빈 줄 = 이벤트 끝
    if (line.startsWith(':')) return;            // ": keep-alive" 같은 주석
    const colon = line.indexOf(':');
    const field = colon < 0 ? line : line.slice(0, colon);
    let value = colon < 0 ? '' : line.slice(colon + 1);
    if (value.startsWith(' ')) value = value.slice(1);   // 공백 한 칸만
    if (field === 'event') eventName = value;
    else if (field === 'data') dataLines.push(value);
    // id, retry 는 이 화면에서 쓰지 않는다 (재연결을 안 하니까)
  }

  return {
    push(text) {
      buffer += text;
      // 줄 끝은 \r\n, \n, \r 셋 다 허용 (규격). 조각이 \r 로 끝나면 다음 조각이 \n 으로 시작할 수 있다
      // → 지금 \r 을 줄 끝으로 처리하면 빈 줄이 하나 더 생겨 이벤트가 잘린다. 그래서 끝의 \r 은 들고 있는다.
      const holdCr = buffer.endsWith('\r');
      const text2 = holdCr ? buffer.slice(0, -1) : buffer;
      const lines = text2.split(/\r\n|\r|\n/);
      buffer = lines.pop() + (holdCr ? '\r' : '');  // 마지막 조각 = 아직 줄이 안 끝난 꼬리
      for (const line of lines) handleLine(line);
    },
    end() {
      // 스트림이 빈 줄 없이 끝나면 마지막 이벤트는 버린다 (규격: 끝나지 않은 이벤트는 전달하지 않음)
      buffer = '';
      eventName = '';
      dataLines = [];
    },
  };
}
