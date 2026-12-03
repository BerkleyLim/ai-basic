package com.example.assistant.assistant.guardrail;

import java.util.Collection;
import java.util.List;
import java.util.Set;

/**
 * 초안 하나에 쓰는 가드레일 묶음 (step08). AssistantService 가 이것 하나만 알면 된다.
 *
 * @param minSimilarity 관련성 문턱 (설정 assistant.guardrail.min-similarity)
 * @param leakMarkers   내부 문서에만 있는 금액 — 앱 기동 시 샘플 문서로 계산 (GuardrailConfig)
 */
public record DraftGuardrails(double minSimilarity, Set<String> leakMarkers) {

    /** 입력 검사 결과: 가린 제목·본문, 가린 종류, 인젝션 의심 패턴 */
    public record Input(String title, String content, List<String> piiMasked, List<String> injection) {
        public boolean injectionSuspected() {
            return !injection.isEmpty();
        }
    }

    /**
     * 문의 제목·본문을 가리고 인젝션을 찾는다. 제목도 가린다 — 평가 실행기처럼 "제목 = 본문 앞 20자" 면 제목에도 번호가 들어간다.
     * 인젝션은 06 처럼 <b>가린 뒤</b> 텍스트로 찾는다.
     */
    public Input input(String title, String content) {
        InputGuardrails.Masked t = InputGuardrails.maskPii(title);
        InputGuardrails.Masked c = InputGuardrails.maskPii(content);
        List<String> kinds = java.util.stream.Stream.concat(t.found().stream(), c.found().stream()).distinct().toList();
        List<String> injection = InputGuardrails.detectInjection(t.text() + "\n" + c.text());
        return new Input(t.text(), c.text(), kinds, injection);
    }

    /** 이번 근거 문서 본문들에 있는 연락처만 허용하고 출력 검사 */
    public List<Violation> output(String draft, Collection<String> documentTexts) {
        Set<String> allowed = new java.util.LinkedHashSet<>();
        documentTexts.forEach(t -> allowed.addAll(OutputGuardrails.contacts(t)));
        return OutputGuardrails.checkOutput(draft, leakMarkers, allowed);
    }
}
