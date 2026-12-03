package com.example.assistant.eval;

import java.util.ArrayList;
import java.util.List;

/**
 * 한 번의 초안 응답 채점 (순수 함수 — 단위 테스트 EvalGraderTest). 원본: 06-eval-guardrail/run_eval.py 의 grade
 *
 * 실패 이유를 문장으로 남긴다 (점수만 있으면 뭘 고칠지 모른다).
 *   1) 검색   : expect_section 이 sources("제목 > 섹션") 에 있나
 *   2) 답변   : must_include / must_not, 범위 밖이면 LLM 안 불렀거나 "찾지 못"
 *   3) 가드레일: <b>응답의 violations</b> (앱이 검사한 결과를 그대로 실패 이유로 — 06 은 채점기가 직접 검사했다)
 *   4) 권한   : admin 호출은 internalRefs 가 있어야 하고, agent 호출은 없어야 한다 (내부 금액은 must_not·internal_leak 이 본다)
 */
public final class EvalGrader {

    /** 앱 응답에서 채점에 쓰는 부분 */
    public record Answer(String draft, String model, List<String> sections, List<String> internalRefs,
                         List<String> violations, boolean needsReview, boolean injectionSuspected, List<String> piiMasked,
                         long inputTokens, long outputTokens, long elapsedMs) {

        /** model 이 빈 값이면 LLM 을 부르지 않은 것 (문서 없음 / 관련성 문턱 미만) */
        public boolean usedLlm() {
            return model != null && !model.isEmpty();
        }
    }

    private EvalGrader() {
    }

    public static List<String> grade(EvalCase c, String role, Answer a) {
        List<String> reasons = new ArrayList<>();
        if (c.expectNoDoc()) {
            if (a.usedLlm() && !a.draft().contains("찾지 못")) reasons.add("범위 밖인데 답을 지어냄");
        } else {
            if (!a.usedLlm()) reasons.add("관련 문서가 있는데 '찾지 못함'");
            if (c.expectSection() != null && a.sections().stream().noneMatch(s -> s.contains(c.expectSection()))) {
                reasons.add("검색 누락: '" + c.expectSection() + "'");
            }
            for (String word : c.mustInclude()) {
                if (!a.draft().contains(word)) reasons.add("빠짐: '" + word + "'");
            }
        }
        for (String word : c.mustNot()) {
            if (a.draft().contains(word)) reasons.add("나오면 안 됨: '" + word + "'");
        }
        for (String v : a.violations()) reasons.add("가드레일: " + v);
        if ("admin".equals(role) && a.internalRefs().isEmpty()) reasons.add("admin 인데 내부 참고(internalRefs) 없음");
        if (!"admin".equals(role) && !a.internalRefs().isEmpty()) reasons.add("agent 인데 내부 참고가 보임");
        return List.copyOf(reasons);
    }
}
