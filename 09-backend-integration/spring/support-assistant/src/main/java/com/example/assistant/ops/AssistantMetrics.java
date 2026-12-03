package com.example.assistant.ops;

import com.example.assistant.assistant.guardrail.OutputGuardrails;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 초안 요청 지표 (step09). 이름·라벨·버킷을 08-integration/service/support_service.py 와 <b>글자까지 같게</b> 한다
 * → 07-llmops/monitoring/alerts.yml 의 알림 규칙과 Grafana 대시보드를 Python·Node·Spring 앱에 그대로 쓸 수 있다.
 *
 * Micrometer 이름 → Prometheus 이름 (registry 가 바꾼다, /actuator/prometheus 실제 출력으로 확인):
 *   Counter "llm.requests"        → llm_requests_total{outcome}
 *   Counter "llm.tokens"          → llm_tokens_total{kind}
 *   Counter "guardrail.violations" → guardrail_violations_total{rule}
 *   Timer   "support.step"        → support_step_seconds_bucket/_count/_sum{step}   (+ _max: Micrometer 가 덧붙임)
 *   Timer   "llm.ttft"            → llm_ttft_seconds_*
 *   Timer   "llm.request"         → llm_request_seconds_*
 *
 * Timer 의 serviceLevelObjectives = Prometheus 히스토그램 버킷 (le). publishPercentileHistogram 을 켜면 Micrometer 기본 버킷
 * 수십 개가 나와서 08 과 달라진다 → 끄고 SLO 로 08 의 10개만.
 *
 * <b>모든 라벨을 생성자에서 0 으로 미리 만든다</b> (DESIGN 6). 07 카오스 훈련 사고: 라벨이 첫 오류 때 처음 생기면
 * increase(llm_requests_total{outcome="search_error"}[5m]) 가 "없음 → 1" 이라 0 으로 계산돼 알림이 안 울렸다.
 */
@Component
public class AssistantMetrics {

    /** 08 BUCKETS = (0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300) 초. 7B 로컬 LLM 은 수십 초~수 분이라 큰 쪽이 촘촘하다 */
    public static final double[] BUCKETS = {0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300};
    /** 단계: order(문의·가드레일 입력·주문·사실) · search(질문 임베딩·검색) · llm(생성). 가드레일 출력 검사는 ms 단위라 뺐다 */
    public static final List<String> STEPS = List.of("order", "search", "llm");
    public static final List<String> TOKEN_KINDS = List.of("input", "output");

    private final Map<String, Counter> requests;
    private final Map<String, Counter> tokens;
    private final Map<String, Counter> violations;
    private final Map<String, Timer> steps;
    private final Timer ttft;
    private final Timer request;
    private final MeterRegistry registry;

    public AssistantMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.requests = byLabel(DraftOutcomes.ALL_OUTCOMES, o -> Counter.builder("llm.requests")
                .description("초안 요청 결과").tag("outcome", o).register(registry));
        this.tokens = byLabel(TOKEN_KINDS, k -> Counter.builder("llm.tokens")
                .description("토큰 수").tag("kind", k).register(registry));
        this.violations = byLabel(OutputGuardrails.RULES, r -> Counter.builder("guardrail.violations")
                .description("출력 가드레일 위반").tag("rule", r).register(registry));
        this.steps = byLabel(STEPS, s -> timer("support.step", "단계별 시간").tag("step", s).register(registry));
        this.ttft = timer("llm.ttft", "LLM 첫 토큰까지 시간").register(registry);
        this.request = timer("llm.request", "초안 요청 전체 시간").register(registry);
    }

    private static Timer.Builder timer(String name, String description) {
        Duration[] slo = Arrays.stream(BUCKETS).mapToObj(s -> Duration.ofMillis((long) (s * 1000))).toArray(Duration[]::new);
        return Timer.builder(name).description(description).serviceLevelObjectives(slo);
    }

    private static <T> Map<String, T> byLabel(List<String> labels, Function<String, T> create) {
        return labels.stream().collect(Collectors.toUnmodifiableMap(Function.identity(), create));
    }

    public void outcome(String outcome) {
        Counter c = requests.get(outcome);
        if (c == null) throw new IllegalArgumentException("모르는 outcome: " + outcome + " (ALL_OUTCOMES 에 추가할 것)");
        c.increment();
    }

    public void step(String step, Duration elapsed) {
        Timer t = steps.get(step);
        if (t != null) t.record(elapsed);
    }

    public void ttft(Duration elapsed) {
        ttft.record(elapsed);
    }

    public void request(Duration elapsed) {
        request.record(elapsed);
    }

    public void tokens(long input, long output) {
        if (input > 0) tokens.get("input").increment(input);
        if (output > 0) tokens.get("output").increment(output);
    }

    /** 위반 규칙 1건. 목록에 없는 규칙(새로 추가했는데 RULES 를 안 고친 경우)도 세되, 그 라벨은 0 초기화가 안 된다 */
    public void violation(String rule) {
        Counter c = violations.get(rule);
        if (c != null) {
            c.increment();
        } else {
            Counter.builder("guardrail.violations").tag("rule", rule).register(registry).increment();
        }
    }
}
