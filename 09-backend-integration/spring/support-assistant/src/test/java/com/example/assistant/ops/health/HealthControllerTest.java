package com.example.assistant.ops.health;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.LinkedHashMap;
import java.util.Map;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** step09: /health/ready 는 의존성 따라 200/503 (step10: 503 은 db 만, llm·embedding 은 degraded), /health/live 는 의존성과 무관하게 항상 200 */
@WebMvcTest(HealthController.class)
class HealthControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DependencyHealth health;

    private static DependencyHealth.Report report(String db, String embedding) {
        Map<String, String> checks = new LinkedHashMap<>();
        checks.put("db", db);
        checks.put("llm", "ok (qwen2.5:7b)");
        checks.put("embedding", embedding);
        return DependencyHealth.Report.of(checks);
    }

    @Test
    void 의존성이_다_ok_면_200() throws Exception {
        when(health.check()).thenReturn(report("ok (chunks=17)", "ok (bge-m3)"));

        mvc.perform(get("/health/ready")).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.checks.embedding").value("ok (bge-m3)"))
                .andExpect(jsonPath("$.degraded").isEmpty());
        mvc.perform(get("/health")).andExpect(status().isOk());
    }

    @Test
    void 임베딩_down_은_200_degraded_트래픽을_빼지_않는다() throws Exception {
        // step10: 부하 때 LLM·임베딩 검사가 흔들려도 문의 목록 같은 기존 기능까지 끊기면 안 된다
        when(health.check()).thenReturn(report("ok (chunks=17)", "down: ConnectException"));

        mvc.perform(get("/health/ready")).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.checks.embedding").value("down: ConnectException"))
                .andExpect(jsonPath("$.degraded[0]").value("embedding"));
    }

    @Test
    void db_down_이면_ready_는_503_live_는_200() throws Exception {
        when(health.check()).thenReturn(report("down: DataAccessResourceFailureException", "ok (bge-m3)"));

        mvc.perform(get("/health/ready")).andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.checks.db").value("down: DataAccessResourceFailureException"));
        mvc.perform(get("/health")).andExpect(status().isServiceUnavailable());
        mvc.perform(get("/health/live")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("UP"));
        verify(health, times(2)).check();   // live 는 의존성을 부르지도 않는다
    }
}
