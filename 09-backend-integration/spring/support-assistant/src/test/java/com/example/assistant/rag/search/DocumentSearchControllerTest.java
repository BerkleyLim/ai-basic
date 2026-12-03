package com.example.assistant.rag.search;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** step07: 검색 확인용 API — 헤더 → 볼 수 있는 권한 목록, 결과 모양 */
@WebMvcTest(DocumentSearchController.class)
class DocumentSearchControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DocumentRetriever retriever;

    @Test
    void 기본은_agent_만_admin_헤더면_agent_admin() throws Exception {
        when(retriever.hybridSearch(anyString(), anyList(), anyInt())).thenReturn(List.of(
                new SearchHit(1, 1, "환불 및 반품 규정", "1. 환불 기간", "docs/refund_policy.md", "내용", 0.0325)));

        mvc.perform(get("/documents/search").param("q", "환불은 언제 들어오나요?"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].title").value("환불 및 반품 규정"))
                .andExpect(jsonPath("$[0].score").value(0.0325))
                .andExpect(jsonPath("$[0].content").doesNotExist());
        mvc.perform(get("/documents/search").param("q", "환불").param("k", "2").header("X-User-Role", "admin"))
                .andExpect(status().isOk());

        verify(retriever).hybridSearch("환불은 언제 들어오나요?", List.of("agent"), 4);
        verify(retriever).hybridSearch("환불", List.of("agent", "admin"), 2);
    }

    @Test
    void 잘못된_역할_빈_질문은_400() throws Exception {
        mvc.perform(get("/documents/search").param("q", "환불").header("X-User-Role", "guest")).andExpect(status().isBadRequest());
        mvc.perform(get("/documents/search").param("q", " ")).andExpect(status().isBadRequest());
        verifyNoInteractions(retriever);
    }
}
