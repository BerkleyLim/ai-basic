package com.example.assistant.rag.document;

import com.example.assistant.common.BadRequestException;
import com.example.assistant.rag.RagProperties;
import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import com.example.assistant.rag.embedding.EmbeddingClient;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Duration;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/** step06: 순서가 핵심 — 임베딩(트랜잭션 밖) → 짧은 트랜잭션(삭제 → insert). 임베딩 실패면 DB 는 그대로. */
class DocumentIngestServiceTest {

    private final EmbeddingClient embeddingClient = mock(EmbeddingClient.class);
    private final DocumentRepository repository = mock(DocumentRepository.class);
    private final PlatformTransactionManager txManager = mock(PlatformTransactionManager.class);
    private final DocumentIngestService service = new DocumentIngestService(embeddingClient, repository,
            new TransactionTemplate(txManager),
            new RagProperties(new RagProperties.Embedding("http://x/v1", "", "bge-m3", 3, Duration.ofSeconds(1)),
                    new RagProperties.Chunk(300, 50)));

    private static final SourceDocument DOC = new SourceDocument("배송 안내", "agent", "docs/shipping.md",
            "# 배송 안내\n\n## 1. 배송 기간\n결제 후 1~3일\n\n## 2. 배송비\n3만 원 이상 무료\n");

    @Test
    void 임베딩_먼저_트랜잭션_밖에서_그다음_짧은_트랜잭션에서_교체() {
        when(embeddingClient.model()).thenReturn("bge-m3");
        when(embeddingClient.embed(anyList())).thenReturn(List.of(new float[]{1, 0, 0}, new float[]{0, 1, 0}));
        when(repository.insertDocument(DOC)).thenReturn(7L);

        DocumentDto.IngestResponse result = service.ingest(DOC);

        assertThat(result).isEqualTo(new DocumentDto.IngestResponse(7L, "배송 안내", "agent", 2, "bge-m3"));
        InOrder order = inOrder(embeddingClient, txManager, repository);
        order.verify(embeddingClient).embed(List.of("[배송 안내 > 1. 배송 기간]\n결제 후 1~3일", "[배송 안내 > 2. 배송비]\n3만 원 이상 무료"));
        order.verify(txManager).getTransaction(any());                 // 트랜잭션은 임베딩이 끝난 뒤에 시작
        order.verify(repository).deleteBySourceUri("docs/shipping.md");  // 같은 문서가 있으면 지우고
        order.verify(repository).insertDocument(DOC);
        order.verify(repository).insertChunks(eq(7L), anyList(), anyList(), eq("bge-m3"));
        order.verify(txManager).commit(any());
    }

    @Test
    void 임베딩이_실패하면_DB_는_건드리지_않는다() {
        when(embeddingClient.embed(anyList())).thenThrow(new EmbeddingUnavailableException("임베딩 서버 연결 실패", null));

        assertThatThrownBy(() -> service.ingest(DOC)).isInstanceOf(EmbeddingUnavailableException.class);

        verifyNoInteractions(repository, txManager);   // 이전 버전이 그대로 남는다
    }

    @Test
    void 내용_있는_섹션이_없으면_임베딩도_안_부르고_400() {
        SourceDocument empty = new SourceDocument("빈 문서", "agent", "docs/empty.md", "# 빈 문서\n\n## 1. 제목만\n   \n");

        assertThatThrownBy(() -> service.ingest(empty)).isInstanceOf(BadRequestException.class);

        verifyNoInteractions(embeddingClient, repository, txManager);
    }
}
