package com.example.assistant.ops.health;

import com.example.assistant.ai.AiProperties;
import com.example.assistant.rag.RagProperties;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

import javax.sql.DataSource;
import java.time.Duration;

/**
 * step09: readiness 검사 Bean + Actuator 연결.
 *
 *   /health, /health/ready, /health/live   ← HealthController (Node·Python 과 같은 경로·같은 JSON)
 *   /actuator/health/readiness            ← readiness 그룹 = readinessState + 아래 "dependencies" (같은 검사)
 *   /actuator/health/liveness             ← liveness 그룹 = livenessState 만 (의존성 안 봄)
 */
@Configuration
public class HealthConfig {

    @Bean
    public DependencyHealth dependencyHealth(AiProperties ai, RagProperties rag, DataSource dataSource,
                                             @Value("${ops.health.timeout:3s}") Duration timeout) {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);
        jdbc.setQueryTimeout((int) Math.max(1, timeout.toSeconds()));   // SQL 이 오래 걸리면 DB 쪽에서 끊는다
        // ai.provider=anthropic(비교용)이면 자체 LLM 은 검사하지 않는다 (외부 API 를 헬스체크마다 부르지 않는다)
        DependencyHealth.ModelEndpoint llm = "anthropic".equals(ai.provider()) || ai.local() == null ? null
                : new DependencyHealth.ModelEndpoint(ai.local().baseUrl(), ai.local().apiKey(), ai.local().model());
        DependencyHealth.ModelEndpoint embedding = new DependencyHealth.ModelEndpoint(
                rag.embedding().baseUrl(), rag.embedding().apiKey(), rag.embedding().model());
        return new DependencyHealth(llm, embedding,
                () -> jdbc.queryForObject("SELECT count(*) FROM support.document_chunk", Long.class), timeout);
    }

    /** Actuator 쪽 이름 "dependencies" (Bean 이름에서 HealthIndicator 를 뗀 것). application.yml 의 readiness 그룹에 넣었다 */
    @Bean
    public HealthIndicator dependenciesHealthIndicator(DependencyHealth health) {
        return () -> {
            DependencyHealth.Report r = health.check();
            // Actuator readiness 그룹도 같은 판정 (db 만 DOWN 을 만든다). degraded 는 상세로
            return (r.up() ? Health.up() : Health.down()).withDetails(r.checks()).withDetail("degraded", r.degraded()).build();
        };
    }
}
