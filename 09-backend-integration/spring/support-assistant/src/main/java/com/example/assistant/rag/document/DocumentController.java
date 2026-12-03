package com.example.assistant.rag.document;

import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * step06: FAQ·규정 문서 등록 API (관리자용). 검색은 step07.
 *
 * 기동 시 자동 등록은 하지 않는다 — 임베딩 서버가 꺼져 있어도 앱(문의 CRUD 등)은 떠야 하므로.
 */
@RestController
@RequestMapping("/documents")
@RequiredArgsConstructor
public class DocumentController {

    private final DocumentIngestService ingestService;

    /** 문서 1건 등록. 같은 sourceUri 로 다시 보내면 교체 */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public DocumentDto.IngestResponse ingest(@RequestBody @Valid DocumentDto.IngestRequest req) {
        return ingestService.ingest(new SourceDocument(req.title(), req.accessRole(), req.sourceUri(), req.body()));
    }

    /** 앱 안 샘플 4개(src/main/resources/docs) 등록 → 문서별 등록 결과 */
    @PostMapping("/sample")
    public List<DocumentDto.IngestResponse> ingestSamples() {
        return ingestService.ingestSamples();
    }

    @GetMapping
    public List<DocumentDto.Summary> findAll() {
        return ingestService.findAll();
    }
}
