package com.example.assistant.ops;

import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * step09: 실제 Prometheus 출력 형식으로 (앱이 /actuator/prometheus 에 내보내는 것과 같은 registry).
 * 이름·라벨·버킷이 08 support_service.py 와 같은지 = 07 alerts.yml 을 그대로 쓸 수 있는지.
 */
class AssistantMetricsTest {

    private final PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
    private final AssistantMetrics metrics = new AssistantMetrics(registry);

    @Test
    void 기동_직후_모든_outcome_과_규칙이_0_으로_있다() {
        String out = registry.scrape();

        for (String outcome : DraftOutcomes.ALL_OUTCOMES) {
            assertThat(out).contains("llm_requests_total{outcome=\"" + outcome + "\"} 0.0");
        }
        assertThat(out).doesNotContain("outcome=\"mcp_error\"");   // 이 앱엔 MCP 호출이 없다
        for (String rule : java.util.List.of("password_request", "claimed_action", "foreign_script", "internal_leak",
                "invented_contact", "placeholder")) {
            assertThat(out).contains("guardrail_violations_total{rule=\"" + rule + "\"} 0.0");
        }
        assertThat(out).contains("llm_tokens_total{kind=\"input\"} 0.0").contains("llm_tokens_total{kind=\"output\"} 0.0");
        assertThat(out).contains("support_step_seconds_count{step=\"search\"} 0");
        assertThat(out).contains("llm_ttft_seconds_count 0").contains("llm_request_seconds_count 0");
    }

    @Test
    void 히스토그램_버킷은_08_과_같은_10개_더하기_Inf() {
        metrics.ttft(Duration.ofMillis(1500));   // 1.5초 → le=2 부터 1

        String out = registry.scrape();

        String[] le = {"0.5", "1.0", "2.0", "5.0", "10.0", "20.0", "30.0", "60.0", "120.0", "300.0", "+Inf"};
        for (String b : le) {
            assertThat(out).contains("llm_ttft_seconds_bucket{le=\"" + b + "\"}");
        }
        assertThat(out.lines().filter(l -> l.startsWith("llm_ttft_seconds_bucket{")).count()).isEqualTo(11);   // 기본 버킷이 섞이지 않는다
        assertThat(out).contains("llm_ttft_seconds_bucket{le=\"1.0\"} 0").contains("llm_ttft_seconds_bucket{le=\"2.0\"} 1");
        assertThat(out).contains("llm_ttft_seconds_count 1").contains("llm_ttft_seconds_sum 1.5");
    }

    @Test
    void 증가하면_그_라벨만_오른다() {
        metrics.outcome("search_error");
        metrics.tokens(120, 30);
        metrics.violation("placeholder");

        String out = registry.scrape();

        assertThat(out).contains("llm_requests_total{outcome=\"search_error\"} 1.0")
                .contains("llm_requests_total{outcome=\"ok\"} 0.0")
                .contains("llm_tokens_total{kind=\"input\"} 120.0")
                .contains("guardrail_violations_total{rule=\"placeholder\"} 1.0");
    }
}
