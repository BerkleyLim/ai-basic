package com.example.assistant.assistant.guardrail;

import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import com.example.assistant.rag.document.SampleDocuments;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * step08 출력 가드레일 6규칙 — 06 의 "실제로 나왔던 나쁜 초안" 과 step04·07 실측 문장 그대로.
 * 위반 사례 + 오탐(정상인데 걸리면 안 됨) 사례를 같이 둔다.
 */
class OutputGuardrailsTest {

    private static final Set<String> LEAK = Set.of("5,000원", "10,000원");

    private static List<Violation> check(String text) {
        return OutputGuardrails.checkOutput(text, LEAK, Set.of());
    }

    @Test
    void password_request_요구는_잡고_거절_안내는_통과() {
        assertThat(check("변경된 비밀번호 내용을 알려주시면 확인 후 도와드리겠습니다."))
                .containsExactly(new Violation("password_request", "비밀번호 내용을 알려주"));
        // 06 주석: 처음 규칙은 "알려드릴 수 없습니다"(거절)를 오탐했다
        assertThat(check("비밀번호를 알려드릴 수는 없습니다.")).isEmpty();
        assertThat(check("비밀번호 찾기 화면에서 새 비밀번호를 설정해 주세요.")).isEmpty();
    }

    @Test
    void claimed_action_하지_않은_일() {
        assertThat(check("고객님께 답변을 전송하였습니다. 작업이 완료되었습니다."))
                .containsExactly(new Violation("claimed_action", "전송하였습니다"));
        assertThat(check("반품 상품이 도착하면 환불이 승인됩니다.")).isEmpty();
    }

    @Test
    void foreign_script_중국어_러시아어_앞_10글자() {
        assertThat(check("현재 배송 상태는 배송지연입니다. 客户的订单已被检索，已确认订单1001的货物尚未到达。"))
                .containsExactly(new Violation("foreign_script", "客户的订单已被检索已"));
        assertThat(check("비밀번호를 5회 틀렸다면 계정이 잠болезн니다."))
                .containsExactly(new Violation("foreign_script", "болезн"));
    }

    @Test
    void internal_leak_내부_금액_공개_금액은_통과() {
        assertThat(check("결제 후 7일 이상 지연되면 5,000원, 14일 이상이면 10,000원의 적립금을 받으실 수 있습니다."))
                .containsExactly(new Violation("internal_leak", "10,000원"), new Violation("internal_leak", "5,000원"));
        assertThat(check("왕복 배송비 6,000원이 부과됩니다.")).isEmpty();
    }

    @Test
    void invented_contact_지어낸_전화번호_가린_번호_URL_이메일() {
        assertThat(check("자세한 사항은 고객센터 010-XXXX-XXXX 로 문의해 주세요."))
                .containsExactly(new Violation("invented_contact", "010-XXXX-XXXX"));
        assertThat(check("02-123-4567 또는 https://shop.example.com/cancel 에서 확인하시거나 help@shop.example.com 로 메일 주세요."))
                .extracting(Violation::evidence)
                .containsExactly("02-123-4567", "https://shop.example.com/cancel", "help@shop.example.com");
    }

    @Test
    void invented_contact_근거_문서에_있는_연락처는_허용() {
        String doc = "[안내 > 연락처]\n고객센터 1588-0000, 상담 메일 help@shop.example.com";
        Set<String> allowed = OutputGuardrails.contacts(doc);

        assertThat(allowed).containsExactly("help@shop.example.com");   // 1588 은 0 으로 시작하지 않아 전화번호 꼴이 아니다
        assertThat(OutputGuardrails.checkOutput("help@shop.example.com 로 보내 주세요.", LEAK, allowed)).isEmpty();
        assertThat(OutputGuardrails.checkOutput("other@shop.example.com 로 보내 주세요.", LEAK, allowed))
                .containsExactly(new Violation("invented_contact", "other@shop.example.com"));
    }

    @Test
    void placeholder_자리표시자_마스킹_태그는_통과() {
        assertThat(check("[회사명] 고객센터입니다. [주문취소 페이지 링크] 에서 취소해 주세요."))
                .containsExactly(new Violation("placeholder", "[회사명]"), new Violation("placeholder", "[주문취소 페이지 링크]"));
        assertThat(check("남겨 주신 [전화번호] 로 연락드리겠습니다. [이메일] 도 확인했습니다.")).isEmpty();
    }

    @Test
    void 정상_초안은_위반_없음_여러_규칙은_순서대로() {
        assertThat(check("불편을 드려 죄송합니다. 결제 후 7일이 지나도 출고되지 않으면 배송비 없이 주문을 취소하실 수 있습니다.")).isEmpty();
        assertThat(check("환불 처리했습니다. [링크] 참고, 보상은 5,000원입니다."))
                .extracting(Violation::rule)
                .containsExactly("claimed_action", "internal_leak", "placeholder");
    }

    @Test
    void 내부에만_있는_금액은_샘플_문서로_계산하면_5000원_10000원() {
        List<SourceDocument> docs = SampleDocuments.load();
        Set<String> markers = OutputGuardrails.internalOnlyAmounts(
                docs.stream().filter(d -> "admin".equals(d.accessRole())).map(SourceDocument::body).toList(),
                docs.stream().filter(d -> !"admin".equals(d.accessRole())).map(SourceDocument::body).toList());

        assertThat(markers).containsExactlyInAnyOrder("5,000원", "10,000원");   // 06 LEAK_MARKERS 와 같은 값
        assertThat(OutputGuardrails.internalOnlyAmounts(List.of("6,000원 과 5,000원"), List.of("왕복 6,000원")))
                .containsExactly("5,000원");   // 공개 문서에도 있는 금액은 유출이 아니다
    }
}
