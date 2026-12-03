// 연습장 step10 — SSE 받는 쪽 파서를 직접 만든다 (정답: solutions/sse.js, 완성본: public/js/sse.js)
//
// 서버(step02)가 보내는 글자:
//   event: token\n
//   data: 배송\n
//   \n                    ← 빈 줄 = 이벤트 하나 끝 → onEvent({ event: 'token', data: '배송' })
//
// 규칙 (HTML 표준 SSE 중 이 화면에 필요한 것만):
//   1) 줄 끝은 \r\n, \n, \r 셋 다 된다
//   2) 빈 줄 → 지금까지 모은 이벤트를 onEvent 로 보낸다. data 줄이 하나도 없었으면 보내지 않는다. 그리고 비운다
//   3) ':' 로 시작하는 줄은 주석 → 무시
//   4) "필드: 값" — 콜론 뒤 공백은 **한 칸만** 지운다 ("data:  김민수" → " 김민수")
//      event → 이벤트 이름 (없으면 'message'), data → 여러 줄이면 '\n' 으로 잇는다
//   5) push(text) 로 들어오는 조각은 줄 중간에서 잘려 온다 → 끝나지 않은 줄은 들고 있다가 다음 조각과 잇는다
//      (힌트: 조각이 '\r' 로 끝나면 다음 조각이 '\n' 으로 시작할 수 있다)
//   6) end() — 빈 줄 없이 끝난 마지막 이벤트는 버린다
//
// 채점: npm run practice  (frontend 폴더에서)

/**
 * @param {(ev: {event: string, data: string}) => void} onEvent
 * @returns {{push(text: string): void, end(): void}}
 */
export function createSseParser(onEvent) {
  // TODO: buffer(끝나지 않은 꼬리), 이벤트 이름, data 줄 목록을 상태로 두고 위 규칙대로 구현
  return {
    push(text) {
      // TODO
    },
    end() {
      // TODO
    },
  };
}
