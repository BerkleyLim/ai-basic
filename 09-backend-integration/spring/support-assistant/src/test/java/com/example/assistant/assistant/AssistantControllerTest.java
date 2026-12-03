package com.example.assistant.assistant;

import com.example.assistant.assistant.classify.ClassificationService;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import com.example.assistant.rag.search.SearchUnavailableException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** step07: 초안 API — 검색 실패 503 + stage=search, X-User-Role 전달·검증 (Controller 슬라이스, DB·LLM 없이) */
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
                List.of(new AssistantDto.Source("배송 안내", "2. 배송 지연", "docs/shipping_policy.md")), List.of());
        when(assistantService.draft(anyLong(), anyString())).thenReturn(ok);

        mvc.perform(post("/assistant/tickets/1/draft"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sources[0].sourceUri").value("docs/shipping_policy.md"));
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
}
