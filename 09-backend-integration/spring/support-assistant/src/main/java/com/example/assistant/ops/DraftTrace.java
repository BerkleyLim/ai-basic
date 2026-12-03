package com.example.assistant.ops;

import com.example.assistant.ai.LlmClient.LlmResult;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 초안 요청 하나의 측정 기록 (step09). 요청마다 새로 만들고 AssistantService 가 단계마다 표시한다.
 * 끝나면 {@link DraftMonitor#record} 가 지표와 구조화 로그로 옮긴다 (08 의 timings dict 자리).
 *
 * 스레드 하나(요청 스레드 또는 스트림 가상 스레드)에서만 쓴다.
 */
public final class DraftTrace {

    private final Long ticketId;
    private final boolean stream;
    private final long startedNanos = System.nanoTime();
    private final Map<String, Duration> steps = new LinkedHashMap<>();
    private String stage = "order";
    private long stageStartedNanos = startedNanos;
    private Duration ttft;
    private LlmResult llm;

    public DraftTrace(Long ticketId, boolean stream) {
        this.ticketId = ticketId;
        this.stream = stream;
    }

    /** 지금 단계를 끝내고(시간 기록) 다음 단계를 시작한다. 실패하면 마지막으로 시작한 단계가 로그의 stage 가 된다 */
    public void next(String nextStage) {
        long now = System.nanoTime();
        steps.put(stage, Duration.ofNanos(now - stageStartedNanos));
        stage = nextStage;
        stageStartedNanos = now;
    }

    /** 지금 단계를 끝낸다 (다음 단계 없음) */
    public void end() {
        if (stage != null && !steps.containsKey(stage)) {
            steps.put(stage, Duration.ofNanos(System.nanoTime() - stageStartedNanos));
        }
    }

    /** 스트림의 첫 토큰. LLM 단계 시작부터 잰다 (08 과 같다). 두 번째부터는 무시 */
    public void firstToken() {
        if (ttft == null) ttft = Duration.ofNanos(System.nanoTime() - stageStartedNanos);
    }

    /** LLM 응답 (토큰 수·모델). 거절·잘림으로 예외가 나도 토큰은 이미 썼으므로 checkFinish 전에 기록한다 */
    public void llmResult(LlmResult result) {
        this.llm = result;
    }

    public Long ticketId() {
        return ticketId;
    }

    public boolean stream() {
        return stream;
    }

    public String stage() {
        return stage;
    }

    public Map<String, Duration> steps() {
        return steps;
    }

    public Duration ttft() {
        return ttft;
    }

    public LlmResult llm() {
        return llm;
    }

    public Duration elapsed() {
        return Duration.ofNanos(System.nanoTime() - startedNanos);
    }
}
