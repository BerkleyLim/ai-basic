package com.example.assistant.assistant;

/**
 * SSE 로 글자 조각을 보낼 때 앞 공백이 사라지지 않게 (step02 버그 수정, 09 python 작업 중 발견).
 *
 * Spring 의 SseEmitter 는 "data:" 뒤에 공백 없이 값을 붙인다 (줄바꿈이 있으면 줄마다 "data:").
 * 그런데 SSE 규칙상 브라우저(EventSource)는 "data:" 뒤 **공백 한 칸을 지운다**.
 *   토큰 " 김민수" → "data: 김민수" → 브라우저는 "김민수" → 화면에서 단어가 붙어 버린다 ("고객님김민수")
 * 그래서 줄마다 공백 한 칸을 먼저 붙여 둔다. 브라우저가 그 한 칸만 지우므로 원래 글자가 그대로 남는다.
 */
final class SseText {

    private SseText() {
    }

    static String encode(String token) {
        String normalized = token.replace("\r\n", "\n").replace('\r', '\n');
        return " " + normalized.replace("\n", "\n ");
    }
}
