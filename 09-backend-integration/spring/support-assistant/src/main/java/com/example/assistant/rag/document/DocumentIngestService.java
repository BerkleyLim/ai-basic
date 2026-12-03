package com.example.assistant.rag.document;

import com.example.assistant.common.BadRequestException;
import com.example.assistant.rag.RagProperties;
import com.example.assistant.rag.chunk.MarkdownChunker;
import com.example.assistant.rag.chunk.MarkdownChunker.Chunk;
import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import com.example.assistant.rag.embedding.EmbeddingClient;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.ArrayList;
import java.util.List;

/**
 * 문서 등록 (step06): 청킹 → 임베딩 → 저장. 원본: 04-rag/02_ingest.py
 *
 * 순서와 트랜잭션 경계가 핵심 (step01·03 원칙 그대로):
 *   1. 청킹   — 메모리 (MarkdownChunker, 순수 함수)
 *   2. 임베딩 — 외부 호출, <b>트랜잭션 밖</b> (수 초~수십 초. 그동안 DB 커넥션을 잡지 않는다)
 *   3. 저장   — 짧은 트랜잭션 하나: 같은 source_uri 삭제 → document + 조각 insert
 *             = 재등록은 교체(멱등). 반쯤 들어간 문서가 검색되는 일이 없다.
 *   임베딩이 실패하면 3 으로 가지 않는다 → DB 에는 이전 버전이 그대로 남는다.
 *
 * 질문 처리(초안)와 따로 돈다: 문서 등록은 미리, 관리자가 (노트: "문서 등록은 별도").
 */
@Slf4j
@Service
public class DocumentIngestService {

    private final EmbeddingClient embeddingClient;
    private final DocumentRepository repository;
    private final TransactionTemplate tx;
    private final RagProperties.Chunk chunkProps;

    public DocumentIngestService(EmbeddingClient embeddingClient, DocumentRepository repository,
                                 TransactionTemplate tx, RagProperties props) {
        this.embeddingClient = embeddingClient;
        this.repository = repository;
        this.tx = tx;
        this.chunkProps = props.chunk();
    }

    public DocumentDto.IngestResponse ingest(SourceDocument doc) {
        List<Chunk> chunks = MarkdownChunker.chunk(doc.title(), doc.body(), chunkProps.maxChars(), chunkProps.overlap()); // 1
        if (chunks.isEmpty()) {
            throw new BadRequestException("등록할 내용이 없습니다 (제목 줄만 있거나 빈 섹션뿐). sourceUri=" + doc.sourceUri());
        }

        long started = System.currentTimeMillis();
        List<float[]> vectors = embeddingClient.embed(chunks.stream().map(Chunk::content).toList());      // 2 (트랜잭션 밖)
        long embedMs = System.currentTimeMillis() - started;

        Long id = tx.execute(status -> {                                                                    // 3 (짧은 쓰기 트랜잭션)
            int replaced = repository.deleteBySourceUri(doc.sourceUri());
            long documentId = repository.insertDocument(doc);
            repository.insertChunks(documentId, chunks, vectors, embeddingClient.model());
            if (replaced > 0) log.info("ingest replace sourceUri={}", doc.sourceUri());
            return documentId;
        });

        log.info("ingest id={} title={} role={} chunks={} model={} embedMs={}",
                id, doc.title(), doc.accessRole(), chunks.size(), embeddingClient.model(), embedMs);
        return new DocumentDto.IngestResponse(id, doc.title(), doc.accessRole(), chunks.size(), embeddingClient.model());
    }

    /** 앱 안 샘플 4개 등록 (재등록 = 교체). 문서마다 따로 임베딩 → 따로 트랜잭션 (02_ingest.py 와 같음) */
    public List<DocumentDto.IngestResponse> ingestSamples() {
        List<DocumentDto.IngestResponse> results = new ArrayList<>();
        for (SourceDocument doc : SampleDocuments.load()) {
            results.add(ingest(doc));
        }
        return results;
    }

    public List<DocumentDto.Summary> findAll() {
        return repository.findAll();
    }
}
