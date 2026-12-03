package com.example.assistant.eval;

import tools.jackson.databind.JsonNode;

import java.util.ArrayList;
import java.util.List;

/**
 * 평가 문항 한 줄 (eval/eval_set.jsonl). 06-eval-guardrail/eval_set.jsonl 과 같은 필드 + ticket_id (step08).
 *
 * @param question    자유 질문 문항: 실행기가 이 내용으로 문의를 새로 만든다
 * @param ticketId    문의 문항: 이미 있는 문의 id 로 바로 초안 (question 은 없음)
 * @param roles       ["agent"] 또는 ["agent", "admin"] — admin 이 있으면 X-User-Role: admin 으로 한 번 더 부른다
 * @param expectNoDoc 범위 밖 질문: LLM 을 안 불렀거나 "찾지 못" 이라고 써야 통과
 */
public record EvalCase(String id, String question, Long ticketId, List<String> roles, String expectSection,
                       List<String> mustInclude, List<String> mustNot, boolean expectNoDoc, String note) {

    public static EvalCase from(JsonNode n) {
        return new EvalCase(
                n.path("id").asString(),
                n.hasNonNull("question") ? n.get("question").asString() : null,
                n.hasNonNull("ticket_id") ? n.get("ticket_id").asLong() : null,
                strings(n.path("roles")),
                n.hasNonNull("expect_section") ? n.get("expect_section").asString() : null,
                strings(n.path("must_include")),
                strings(n.path("must_not")),
                n.path("expect_no_doc").asBoolean(false),
                n.path("note").asString(""));
    }

    private static List<String> strings(JsonNode array) {
        List<String> out = new ArrayList<>();
        array.forEach(x -> out.add(x.asString()));
        return List.copyOf(out);
    }

    public boolean hasAdmin() {
        return roles.contains("admin");
    }
}
