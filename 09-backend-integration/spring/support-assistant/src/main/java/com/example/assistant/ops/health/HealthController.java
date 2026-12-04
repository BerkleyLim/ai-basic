package com.example.assistant.ops.health;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * step09: 헬스체크 — Node(8091)·Python(8092) 과 같은 경로, 같은 JSON (세 언어 앱을 같은 compose·같은 스크립트로 본다).
 * Actuator 의 /actuator/health/{liveness,readiness} 도 같이 켜 두었다 (Spring 의 표준 자리, HealthConfig).
 *
 *   GET /health/live  → 항상 200 {"status":"UP"}. 프로세스가 요청을 받을 수 있나만 본다 (의존성 안 봄)
 *   GET /health/ready → 의존성 검사. db 가 down 이면 503. llm·embedding 이 down 이면 200 + degraded (step10)
 *   GET /health       → /health/ready 와 같다 (08 의 /health 와 같은 뜻)
 *
 * 왜 나누나: LLM 서버가 죽었을 때 liveness 가 실패하면 오케스트레이터(Docker·k8s)가 <b>앱을 재시작</b>한다 →
 * 재시작해도 LLM 은 여전히 죽어 있으니 재시작이 무한 반복되고, 그동안 LLM 과 무관한 문의 목록 API 까지 멈춘다.
 * readiness 가 실패하면 "트래픽만 빼고" 앱은 살려 둔다. LLM 이 돌아오면 다시 트래픽을 받는다.
 */
@RestController
public class HealthController {

    private final DependencyHealth health;

    public HealthController(DependencyHealth health) {
        this.health = health;
    }

    @GetMapping("/health/live")
    public Map<String, String> live() {
        return Map.of("status", "UP");
    }

    @GetMapping({"/health", "/health/ready"})
    public ResponseEntity<Map<String, Object>> ready() {
        DependencyHealth.Report r = health.check();
        return ResponseEntity.status(r.up() ? HttpStatus.OK : HttpStatus.SERVICE_UNAVAILABLE)
                .body(body(r));
    }

    /** {"status": "UP"|"DOWN", "checks": {"db": ..., "llm": ..., "embedding": ...}, "degraded": [...]} — 키 순서 고정 */
    private static Map<String, Object> body(DependencyHealth.Report r) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("status", r.status());
        m.put("checks", r.checks());
        m.put("degraded", r.degraded());
        return m;
    }
}
