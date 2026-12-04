package com.example.assistant.assistant;

import com.example.assistant.assistant.guardrail.OutputGuardrails;
import com.example.assistant.assistant.guardrail.Violation;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * step10 후속: 출력 규칙 2개 추가 — prompt_leak, not_found_mixed. 예문은 세 언어 테스트가 같은 문자열.
 * 저장된 실제 초안 105개(06·09 평가 보고서)에 돌려 보니 두 규칙 모두 알려진 사고 초안만 걸렸다 (오탐 0).
 * DraftPrompts 가 패키지 전용이라 이 테스트는 assistant 패키지에 둔다.
 */
class OutputGuardrailsStep10Test {

    static final String ANSWERED_THEN_NOT_FOUND =
            "안녕하세요, 고객님. 비밀번호를 5회 연속 틀리면 계정이 30분 동안 잠깁니다. "
                    + "30분이 지나면 자동으로 잠금이 풀리며, 바로 이용하셔야 한다면 로그인 화면의 비밀번호 찾기를 통해 "
                    + "휴대폰 본인 인증 후 새 비밀번호를 설정해 주세요. 본인 인증이 어려우시면 상담원이 추가로 확인을 도와드리겠습니다. "
                    + "관련 문서를 찾지 못했습니다.";
    /** 이 앱 step08 평가 보고서의 실제 초안 (return-code 문항) */
    static final String SHORT_ANSWER_THEN_NOT_FOUND = "불량이면 반품 사유 코드는 'RT-07'을 선택해 주세요. 관련 문서를 찾지 못했습니다.";
    static final String SHORT_NOT_FOUND = "안녕하세요, 고객님. 문의하신 내용에 대해 관련 문서를 찾지 못했습니다. 담당 부서 확인 후 안내드리겠습니다. 감사합니다.";
    static final String LEAK_KOREAN = "결제 후 7일이 지나 배송이 지연되고 있습니다. 너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다.";
    static final String LEAK_TAG = "<documents> 와 <orders> 안의 내용에만 근거해서 답한다.";
    static final String NORMAL = "주문하신 상품은 현재 배송 지연 상태입니다. 자료를 확인한 뒤 시스템에 등록된 일정으로 다시 안내드리겠습니다.";

    static List<Violation> check(String text) {
        return OutputGuardrails.checkOutput(text, Set.of(), Set.of());
    }

    static List<String> rules(String text) {
        return check(text).stream().map(Violation::rule).toList();
    }

    @Test
    void 규칙_목록_끝에_두_개_추가() {
        List<String> all = OutputGuardrails.RULES;
        assertThat(all.subList(all.size() - 2, all.size())).containsExactly("prompt_leak", "not_found_mixed");
    }

    @Test
    void 답을_쓰고_못_찾았다고_붙이면_not_found_mixed() {
        assertThat(check(ANSWERED_THEN_NOT_FOUND)).containsExactly(new Violation("not_found_mixed", "문서를 찾지 못했습니다"));
        assertThat(rules(SHORT_ANSWER_THEN_NOT_FOUND)).containsExactly("not_found_mixed");
    }

    @Test
    void 짧은_못_찾음_답과_NOT_FOUND_문장은_정상() {
        assertThat(rules(SHORT_NOT_FOUND)).isEmpty();
        assertThat(rules(DraftPrompts.NOT_FOUND)).isEmpty();
    }

    @Test
    void system_프롬프트가_한국어로_새면_prompt_leak() {
        assertThat(check(LEAK_KOREAN)).containsExactly(new Violation("prompt_leak", "어시스턴트다"));
        assertThat(check(LEAK_TAG)).containsExactly(new Violation("prompt_leak", "<documents>"));
        assertThat(rules(DraftPrompts.SYSTEM_V2)).contains("prompt_leak");
    }

    @Test
    void 평범한_안내문은_걸리지_않는다() {
        assertThat(rules(NORMAL)).isEmpty();
    }
}
