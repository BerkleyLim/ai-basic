package com.example.assistant.assistant.guardrail;

/**
 * 출력 가드레일 위반 한 건 (step08). 원본: 06-eval-guardrail/guardrails.py 의 Violation
 *
 * @param rule     규칙 이름 (password_request, claimed_action, foreign_script, internal_leak, invented_contact, placeholder)
 * @param evidence 걸린 부분 그대로 (상담원이 어디를 고쳐야 하는지 바로 보이게)
 */
public record Violation(String rule, String evidence) {
}
