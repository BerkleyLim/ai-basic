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

/** step09: /health/ready 는 의존성 따라 200/503, /health/live 는 의존성과 무관하게 항상 200 */
@WebMvcTest(HealthController.class)
class HealthControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DependencyHealth health;

    private static DependencyHealth.Report report(boolean up, String embedding) {
        Map<String, String> checks = new LinkedHashMap<>();
        checks.put("db", "ok (chunks=17)");
        checks.put("llm", "ok (qwen2.5:7b)");
        checks.put("embedding", embedding);
        return new DependencyHealth.Report(up, checks);
    }

    @Test
    void 의존성이_다_ok_면_200() throws Exception {
        when(health.check()).thenReturn(report(true, "ok (bge-m3)"));

        mvc.perform(get("/health/ready")).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.checks.embedding").value("ok (bge-m3)"));
        mvc.perform(get("/health")).andExpect(status().isOk());
    }

    @Test
    void 하나라도_down_이면_ready_는_503_live_는_200() throws Exception {
        when(health.check()).thenReturn(report(false, "down: ConnectException"));

        mvc.perform(get("/health/ready")).andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.checks.embedding").value("down: ConnectException"));
        mvc.perform(get("/health")).andExpect(status().isServiceUnavailable());
        mvc.perform(get("/health/live")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("UP"));
        verify(health, times(2)).check();   // live 는 의존성을 부르지도 않는다
    }
}
