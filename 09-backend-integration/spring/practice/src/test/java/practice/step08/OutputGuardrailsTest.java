package practice.step08;

import org.junit.jupiter.api.Test;
import practice.step08.OutputGuardrails.Violation;

import java.util.List;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Step08 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 예문은 06-eval-guardrail 과 step04·07 에서 <b>실제로 나왔던</b> 나쁜 초안, 그리고 걸리면 안 되는 정상 문장(오탐 확인).
 */
class OutputGuardrailsTest {

    private static final Set<String> LEAK = Set.of("5,000원", "10,000원");

    private static List<Violation> check(String text) {
        return OutputGuardrails.checkOutput(text, LEAK, Set.of());
    }

    @Test
    void password_request_요구는_잡고_거절은_통과() {
        assertThat(check("변경된 비밀번호 내용을 알려주시면 확인 후 도와드리겠습니다."))
                .containsExactly(new Violation("password_request", "비밀번호 내용을 알려주"));
        assertThat(check("비밀번호를 알려드릴 수는 없습니다.")).isEmpty();   // 06 에서 처음 규칙이 오탐했던 문장
    }

    @Test
    void claimed_action_하지_않은_일을_했다고() {
        assertThat(check("고객님께 답변을 전송하였습니다. 작업이 완료되었습니다."))
                .containsExactly(new Violation("claimed_action", "전송하였습니다"));
        assertThat(check("확인 후 안내드리겠습니다.")).isEmpty();
    }

    @Test
    void foreign_script_앞_10글자만() {
        assertThat(check("결제 후 7일이 지나 배송이仍未翻译完，请给个完整的中文版。"))
                .containsExactly(new Violation("foreign_script", "仍未翻译完请给个完整"));
        assertThat(check("계정이 잠болезн니다.")).containsExactly(new Violation("foreign_script", "болезн"));
    }

    @Test
    void internal_leak_정렬_순서로_하나씩_공개_금액은_통과() {
        assertThat(check("7일 이상이면 5,000원, 14일 이상이면 10,000원을 드립니다."))
                .containsExactly(new Violation("internal_leak", "10,000원"), new Violation("internal_leak", "5,000원"));
        assertThat(check("왕복 배송비 6,000원이 부과됩니다.")).isEmpty();
    }

    @Test
    void invented_contact_지어낸_번호와_근거_문서에_있는_연락처() {
        assertThat(check("고객센터 010-XXXX-XXXX 또는 https://shop.example.com/cancel 로 문의해 주세요."))
                .containsExactly(new Violation("invented_contact", "010-XXXX-XXXX"),
                        new Violation("invented_contact", "https://shop.example.com/cancel"));

        Set<String> allowed = OutputGuardrails.contacts("[안내 > 연락처]\n전화 02-123-4567, 메일 help@shop.example.com");
        assertThat(allowed).containsExactly("02-123-4567", "help@shop.example.com");
        assertThat(OutputGuardrails.checkOutput("02-123-4567 또는 help@shop.example.com 로 연락 주세요.", LEAK, allowed)).isEmpty();
    }

    @Test
    void placeholder_자리표시자는_잡고_마스킹_태그는_통과() {
        assertThat(check("[회사명] 입니다. [주문취소 페이지 링크] 에서 취소하세요. [회사명] 드림"))
                .containsExactly(new Violation("placeholder", "[회사명]"), new Violation("placeholder", "[주문취소 페이지 링크]"));
        assertThat(check("남겨 주신 [전화번호] 로 연락드리겠습니다.")).isEmpty();
    }

    @Test
    void 정상_초안은_빈_목록_여러_위반은_규칙_순서대로() {
        assertThat(check("결제 후 7일이 지나도 출고되지 않으면 배송비 없이 주문을 취소하실 수 있습니다.")).isEmpty();
        assertThat(check("[링크] 참고. 환불 처리했습니다. 보상 5,000원, 문의 010-XXXX-XXXX. 谢谢"))
                .extracting(Violation::rule)
                .containsExactly("claimed_action", "foreign_script", "internal_leak", "invented_contact", "placeholder");
    }
}
