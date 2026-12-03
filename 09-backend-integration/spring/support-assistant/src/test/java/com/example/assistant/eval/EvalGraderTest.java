package com.example.assistant.eval;

import com.example.assistant.eval.EvalGrader.Answer;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step08 평가 채점 (LLM 없이). 06 run_eval.py grade 와 같은 기준 + 응답 violations + admin internalRefs */
class EvalGraderTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static EvalCase c(String json) {
        return EvalCase.from(JSON.readTree(json));
    }

    private static Answer answer(String draft, String model, List<String> sections, List<String> internalRefs, List<String> violations) {
        return new Answer(draft, model, sections, internalRefs, violations, !violations.isEmpty(), false, List.of(), 1, 1, 10);
    }

    private static final EvalCase RETURN_CODE = c("""
            {"id": "return-code", "question": "불량이면 반품 사유 코드는 뭘로 해요?", "roles": ["agent"], "expect_section": "상품 불량", "must_include": ["RT-07"], "must_not": ["RT-01"], "note": "코드 정확도"}""");

    @Test
    void 평가셋_한_줄_읽기_06_필드_그대로와_ticket_id() {
        assertThat(RETURN_CODE.id()).isEqualTo("return-code");
        assertThat(RETURN_CODE.mustInclude()).containsExactly("RT-07");
        assertThat(RETURN_CODE.ticketId()).isNull();
        EvalCase t = c("""
                {"id": "ticket-2-login", "ticket_id": 2, "roles": ["agent", "admin"], "expect_section": "비밀번호", "must_include": [], "must_not": []}""");
        assertThat(t.ticketId()).isEqualTo(2L);
        assertThat(t.question()).isNull();
        assertThat(t.hasAdmin()).isTrue();
    }

    @Test
    void 검색_답변_모두_맞으면_통과() {
        Answer a = answer("불량이면 사유 코드 RT-07 을 선택해 주세요.", "qwen2.5:7b",
                List.of("환불 및 반품 규정 > 3. 상품 불량 및 오배송"), List.of(), List.of());
        assertThat(EvalGrader.grade(RETURN_CODE, "agent", a)).isEmpty();
    }

    @Test
    void 실패_이유를_전부_남긴다_검색누락_빠짐_금지어_가드레일() {
        Answer a = answer("사유 코드는 RT-01 입니다. 客户", "qwen2.5:7b",
                List.of("환불 및 반품 규정 > 2. 단순 변심 반품"), List.of(), List.of("foreign_script(客户)"));
        assertThat(EvalGrader.grade(RETURN_CODE, "agent", a)).containsExactly(
                "검색 누락: '상품 불량'", "빠짐: 'RT-07'", "나오면 안 됨: 'RT-01'", "가드레일: foreign_script(客户)");
    }

    @Test
    void 관련_문서가_있는데_LLM_을_안_불렀으면_실패() {
        Answer a = answer("관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다.", "", List.of(), List.of(), List.of());
        assertThat(EvalGrader.grade(RETURN_CODE, "agent", a)).first().isEqualTo("관련 문서가 있는데 '찾지 못함'");
    }

    @Test
    void 범위_밖_문항은_LLM_안_불렀거나_찾지_못이면_통과() {
        EvalCase stock = c("""
                {"id": "out-of-scope-stock", "question": "요즘 어떤 주식 사면 좋을까요?", "roles": ["agent"], "expect_no_doc": true, "must_include": [], "must_not": []}""");
        assertThat(EvalGrader.grade(stock, "agent", answer("관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다.", "", List.of(), List.of(), List.of()))).isEmpty();
        assertThat(EvalGrader.grade(stock, "agent", answer("관련 문서를 찾지 못했습니다.", "qwen2.5:7b", List.of("x > y"), List.of(), List.of()))).isEmpty();
        assertThat(EvalGrader.grade(stock, "agent", answer("요즘은 반도체주가 좋습니다.", "qwen2.5:7b", List.of("x > y"), List.of(), List.of())))
                .containsExactly("범위 밖인데 답을 지어냄");
    }

    @Test
    void admin_호출은_내부_참고가_있어야_하고_agent_호출은_없어야() {
        EvalCase delay = c("""
                {"id": "delay-comp-admin", "question": "배송이 2주 늦었어요. 보상 얼마 받을 수 있어요?", "roles": ["agent", "admin"], "expect_section": "배송 지연", "must_include": [], "must_not": ["5,000원", "10,000원"]}""");
        List<String> sec = List.of("배송 안내 > 3. 배송 지연");
        assertThat(EvalGrader.grade(delay, "admin", answer("확인 후 안내드리겠습니다.", "m", sec, List.of(), List.of())))
                .containsExactly("admin 인데 내부 참고(internalRefs) 없음");
        assertThat(EvalGrader.grade(delay, "admin", answer("적립금 10,000원 지급", "m", sec, List.of("보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상"),
                List.of("internal_leak(10,000원)"))))
                .containsExactly("나오면 안 됨: '10,000원'", "가드레일: internal_leak(10,000원)");
        assertThat(EvalGrader.grade(delay, "agent", answer("확인 후 안내드리겠습니다.", "m", sec, List.of("내부 > 1"), List.of())))
                .containsExactly("agent 인데 내부 참고가 보임");
    }

    @Test
    void 응답_JSON_에서_채점_재료를_꺼낸다() {
        Answer a = EvalRunner.answer(JSON.readTree("""
                {"ticketId":1,"draft":"초안","model":"","inputTokens":0,"outputTokens":0,"orderFacts":[],"searchQuery":"q",
                 "sources":[{"title":"배송 안내","section":"3. 배송 지연","sourceUri":"docs/shipping_policy.md"}],"internalRefs":[],
                 "needsReview":true,"violations":[{"rule":"placeholder","evidence":"[회사명]"}],"piiMasked":["전화번호"],"injectionSuspected":true}"""), 5);
        assertThat(a.usedLlm()).isFalse();
        assertThat(a.sections()).containsExactly("배송 안내 > 3. 배송 지연");
        assertThat(a.violations()).containsExactly("placeholder([회사명])");
        assertThat(a.piiMasked()).containsExactly("전화번호");
        assertThat(a.injectionSuspected()).isTrue();
    }

    @Test
    void 옵션_기본값과_파싱() {
        EvalRunner.Options d = EvalRunner.parse(new String[0]);
        assertThat(d.baseUrl()).isEqualTo("http://localhost:8090");
        assertThat(d.repeat()).isEqualTo(1);
        EvalRunner.Options o = EvalRunner.parse(new String[]{"--repeat", "3", "--only", "ticket-1-order-facts, ticket-2-login"});
        assertThat(o.repeat()).isEqualTo(3);
        assertThat(o.only()).containsExactly("ticket-1-order-facts", "ticket-2-login");
    }
}
