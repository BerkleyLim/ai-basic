package com.example.assistant.assistant;

import com.example.assistant.ai.AiProperties;
import com.example.assistant.assistant.classify.ClassificationService;
import com.example.assistant.assistant.guardrail.Violation;
import com.example.assistant.rag.RagProperties;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import com.example.assistant.rag.search.SearchUnavailableException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.time.Duration;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** step07: 초안 API — 검색 실패 503 + stage=search, X-User-Role 전달·검증 (Controller 슬라이스, DB·LLM 없이). step08: 가드레일 필드, done 이벤트, 스트림 타임아웃 */
@WebMvcTest(AssistantController.class)
class AssistantControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AssistantService assistantService;

    @MockitoBean
    ClassificationService classificationService;

    @Test
    void 검색_실패는_503_과_stage_search() throws Exception {
        when(assistantService.draft(anyLong(), anyString())).thenThrow(new SearchUnavailableException("문서 검색 실패 (질문 임베딩)",
                new EmbeddingUnavailableException("임베딩 서버 연결 실패", null)));

        mvc.perform(post("/assistant/tickets/1/draft"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.stage").value("search"));
    }

    @Test
    void 역할_헤더_없으면_agent_admin_이면_admin_으로_전달() throws Exception {
        AssistantDto.DraftResponse ok = new AssistantDto.DraftResponse(1L, "초안", "m", 1, 1, List.of(), "q",
                List.of(new AssistantDto.Source("배송 안내", "2. 배송 지연", "docs/shipping_policy.md")), List.of(),
                true, List.of(new Violation("placeholder", "[회사명]")), List.of("전화번호"), false);
        when(assistantService.draft(anyLong(), anyString())).thenReturn(ok);

        mvc.perform(post("/assistant/tickets/1/draft"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sources[0].sourceUri").value("docs/shipping_policy.md"))
                .andExpect(jsonPath("$.needsReview").value(true))                       // step08
                .andExpect(jsonPath("$.violations[0].rule").value("placeholder"))
                .andExpect(jsonPath("$.violations[0].evidence").value("[회사명]"))
                .andExpect(jsonPath("$.piiMasked[0]").value("전화번호"))
                .andExpect(jsonPath("$.injectionSuspected").value(false));
        mvc.perform(post("/assistant/tickets/1/draft").header("X-User-Role", "admin")).andExpect(status().isOk());

        verify(assistantService).draft(1L, "agent");
        verify(assistantService).draft(1L, "admin");
    }

    @Test
    void 역할_헤더가_agent_admin_이_아니면_400() throws Exception {
        mvc.perform(post("/assistant/tickets/1/draft").header("X-User-Role", "root"))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(assistantService);
    }

    @Test
    void done_이벤트는_DraftResponse_에서_ticketId_draft_만_뺀_모양() {
        AssistantDto.DraftResponse r = new AssistantDto.DraftResponse(7L, "초안", "", 0, 0, List.of("사실"), "q", List.of(),
                List.of("내부 > 1"), true, List.of(new Violation("foreign_script", "仍未")), List.of("전화번호"), true);

        Map<String, Object> done = AssistantController.doneEvent(r);

        assertThat(done.keySet()).containsExactly("model", "inputTokens", "outputTokens", "orderFacts", "searchQuery", "sources",
                "internalRefs", "needsReview", "violations", "piiMasked", "injectionSuspected");
        assertThat(done.get("model")).isEqualTo("");   // LLM 안 부름 → null 이 아니라 ""
        assertThat(done.get("needsReview")).isEqualTo(true);
        assertThat(done.get("violations")).isEqualTo(List.of(new Violation("foreign_script", "仍未")));
    }

    @Test
    void 스트림_타임아웃은_생성_타임아웃_임베딩_타임아웃_여유분의_합() {
        AiProperties ai = new AiProperties("local", new AiProperties.Local("u", "", "m", 2048, Duration.ofSeconds(900)), null);
        RagProperties rag = new RagProperties(new RagProperties.Embedding("u", "", "bge-m3", 1024, Duration.ofSeconds(120)), null);

        assertThat(AssistantController.streamTimeout(ai, rag)).isEqualTo(Duration.ofSeconds(900 + 120 + 60));
        assertThat(AssistantController.streamTimeout(null, null)).isEqualTo(Duration.ofSeconds(180));   // 설정 없음 → step07 값
    }
}
