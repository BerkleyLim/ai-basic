package com.example.assistant.rag.document;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

/** step06: 문서 등록 API 요청/응답 */
public final class DocumentDto {

    private DocumentDto() {
    }

    /**
     * POST /documents. body 는 Markdown ("## 섹션" 단위로 자른다). front matter 는 쓰지 않고 title·accessRole 로 받는다.
     * accessRole: agent(상담원·고객 안내용) | admin(내부 문서 — step07 에서 고객용 초안 검색에서 뺀다)
     */
    public record IngestRequest(
            @NotBlank String title,
            @NotNull @Pattern(regexp = "agent|admin", message = "agent 또는 admin 이어야 합니다") String accessRole,
            @NotBlank String sourceUri,
            @NotBlank String body
    ) {
    }

    /** 등록 결과 */
    public record IngestResponse(Long id, String title, String accessRole, int chunkCount, String embeddingModel) {
    }

    /** GET /documents 목록 한 줄 */
    public record Summary(Long id, String title, String accessRole, String sourceUri, int chunkCount, String embeddingModel) {
    }
}
