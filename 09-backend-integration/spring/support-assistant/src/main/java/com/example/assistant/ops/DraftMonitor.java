package com.example.assistant.ops;

import com.example.assistant.ai.LlmClient.LlmResult;
import com.example.assistant.assistant.AssistantDto;
import com.example.assistant.assistant.guardrail.Violation;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 초안 요청이 끝날 때 (성공이든 실패든) 지표를 올리고 <b>구조화 로그 한 줄</b>을 남긴다 (step09).
 *
 * 로그 = JSON 한 줄 (draft_result {...}). 운영자가 grep · 로그 수집기(Loki, ELK)로 "ticket=7 은 어디서 느렸나" 를 찾는 용도.
 *   넣는 것 : ticket, stream, outcome, model, 토큰 수, 단계별 초, ttft, needsReview, 위반 규칙 <b>이름만</b>, (실패) stage · 예외 클래스명
 *   안 넣는 것: 문의 본문 · 초안 본문 · 위반 evidence(초안 일부) · 검색어(문의에서 만든다) · 개인정보
 *   → 로그는 보관 기간이 길고 보는 사람이 많다. 본문이 필요하면 DB 의 문의/초안을 권한 있는 화면에서 본다.
 */
@Slf4j
@Component
public class DraftMonitor {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private final AssistantMetrics metrics;

    public DraftMonitor(AssistantMetrics metrics) {
        this.metrics = metrics;
    }

    /** @param result 성공 응답 (실패면 null) @param error 실패 예외 (성공이면 null) */
    public void record(DraftTrace trace, AssistantDto.DraftResponse result, Throwable error) {
        String outcome = DraftOutcomes.outcomeOf(result, error);
        if (outcome != null) {   // 404·400 등 사용자 오류는 요청 수·요청 시간에 넣지 않는다
            metrics.outcome(outcome);
            metrics.request(trace.elapsed());
        }
        trace.steps().forEach(metrics::step);
        if (trace.ttft() != null) metrics.ttft(trace.ttft());
        LlmResult llm = trace.llm();
        if (llm != null) metrics.tokens(llm.inputTokens(), llm.outputTokens());
        if (result != null) result.violations().forEach(v -> metrics.violation(v.rule()));

        String line = logLine(trace, result, error, outcome);
        if (error == null) {
            log.info("draft_result {}", line);
        } else {
            log.warn("draft_result {}", line);
        }
    }

    /** 구조화 로그 한 줄 (JSON). 본문·PII 가 없는지 테스트로 고정한다 (DraftMonitorTest) */
    static String logLine(DraftTrace trace, AssistantDto.DraftResponse result, Throwable error, String outcome) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("event", "draft");
        m.put("ticket", trace.ticketId());
        m.put("stream", trace.stream());
        m.put("outcome", outcome != null ? outcome : "not_counted");
        LlmResult llm = trace.llm();
        m.put("model", llm != null ? llm.model() : "");
        m.put("inputTokens", llm != null ? llm.inputTokens() : 0);
        m.put("outputTokens", llm != null ? llm.outputTokens() : 0);
        Map<String, Double> steps = new LinkedHashMap<>();
        trace.steps().forEach((k, v) -> steps.put(k, seconds(v)));
        steps.put("total", seconds(trace.elapsed()));
        m.put("steps", steps);
        m.put("ttft", trace.ttft() != null ? seconds(trace.ttft()) : null);
        if (result != null) {
            m.put("needsReview", result.needsReview());
            m.put("violations", result.violations().stream().map(Violation::rule).toList());   // 이름만. evidence 는 초안 일부라 안 넣는다
        } else {
            m.put("needsReview", false);
            m.put("violations", List.of());
        }
        if (error != null) {
            m.put("stage", trace.stage());
            m.put("error", error.getClass().getSimpleName());
            m.put("cause", error.getCause() != null ? error.getCause().getClass().getSimpleName() : null);   // 메시지는 안 넣는다 (서버 응답 본문이 섞일 수 있다)
        }
        return JSON.writeValueAsString(m);
    }

    private static double seconds(Duration d) {
        return Math.round(d.toNanos() / 1e7) / 100.0;   // 소수 둘째 자리 (08 의 round(…, 2))
    }
}
