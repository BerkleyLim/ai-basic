package com.example.assistant.rag.document;

import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** step06: 문서 등록 API — 입력 검증(400), 임베딩 장애(503 + stage=embedding). DB·임베딩 서버 없이 (Controller 슬라이스). */
@WebMvcTest(DocumentController.class)
class DocumentControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DocumentIngestService ingestService;

    private static final String OK_BODY = """
            {"title":"배송 안내","accessRole":"agent","sourceUri":"docs/shipping.md","body":"## 1. 배송 기간\\n결제 후 1~3일"}""";

    @Test
    void 정상_등록은_201() throws Exception {
        when(ingestService.ingest(any())).thenReturn(new DocumentDto.IngestResponse(1L, "배송 안내", "agent", 1, "bge-m3"));

        mvc.perform(post("/documents").contentType(MediaType.APPLICATION_JSON).content(OK_BODY))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.chunkCount").value(1))
                .andExpect(jsonPath("$.embeddingModel").value("bge-m3"));
    }

    @Test
    void 본문이_비면_400() throws Exception {
        mvc.perform(post("/documents").contentType(MediaType.APPLICATION_JSON).content("""
                        {"title":"배송 안내","accessRole":"agent","sourceUri":"docs/shipping.md","body":"   "}"""))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(ingestService);
    }

    @Test
    void 권한이_agent_admin_이_아니면_400() throws Exception {
        mvc.perform(post("/documents").contentType(MediaType.APPLICATION_JSON).content("""
                        {"title":"배송 안내","accessRole":"guest","sourceUri":"docs/shipping.md","body":"## 1\\n내용"}"""))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(ingestService);
    }

    @Test
    void 임베딩_서버_장애는_503_과_stage_embedding() throws Exception {
        when(ingestService.ingest(any())).thenThrow(new EmbeddingUnavailableException("임베딩 서버 연결 실패", null));

        mvc.perform(post("/documents").contentType(MediaType.APPLICATION_JSON).content(OK_BODY))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.stage").value("embedding"));
    }
}
