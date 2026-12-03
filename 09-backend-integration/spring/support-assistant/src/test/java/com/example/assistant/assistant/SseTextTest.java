package com.example.assistant.assistant;

import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/** SSE 앞 공백 보존: Spring 이 쓰는 "data:" + 줄 → 브라우저가 줄마다 앞 공백 한 칸 제거 → 원래 토큰이어야 한다. */
class SseTextTest {

    /** Spring(SseUtils) 이 쓰는 방식 + 브라우저(EventSource) 가 읽는 방식을 흉내 낸다 */
    private static String roundTrip(String token) {
        String wire = Arrays.stream(SseText.encode(token).split("\n", -1)).map(line -> "data:" + line).collect(Collectors.joining("\n"));
        return Arrays.stream(wire.split("\n", -1))
                .map(line -> line.substring("data:".length()))
                .map(v -> v.startsWith(" ") ? v.substring(1) : v)   // SSE 규칙: 한 칸만 지운다
                .collect(Collectors.joining("\n"));
    }

    @Test
    void 앞_공백이_살아남는다() {
        assertThat(roundTrip(" 김민수")).isEqualTo(" 김민수");
        assertThat(roundTrip("고객님")).isEqualTo("고객님");
    }

    @Test
    void 줄바꿈이_있는_토큰() {
        assertThat(roundTrip("입니다.\n 감사합니다")).isEqualTo("입니다.\n 감사합니다");
        assertThat(roundTrip("\n")).isEqualTo("\n");
    }

    @Test
    void 인코딩하지_않으면_공백이_사라진다_버그_재현() {
        String withoutFix = ("data:" + " 김민수").substring("data:".length());
        assertThat(withoutFix.startsWith(" ") ? withoutFix.substring(1) : withoutFix).isEqualTo("김민수");
    }
}
