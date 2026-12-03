package com.example.assistant.rag.document;

import com.example.assistant.rag.chunk.MarkdownChunker.Chunk;
import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.ArrayList;
import java.util.List;

/**
 * support.document / support.document_chunk 저장 (step06). JPA 가 아니라 JdbcTemplate.
 *
 * 왜? vector 타입은 JPA(Hibernate) 기본 매핑이 없다. 의존성(hibernate-vector, pgvector-java)을 늘리는 대신
 * pgvector 가 받는 문자열 "[0.1,0.2,...]" 을 만들어 SQL 에서 ?::vector 로 바꾼다 (04-rag 의 to_pgvector 와 같은 방법).
 * 트랜잭션은 호출하는 쪽(DocumentIngestService 의 TransactionTemplate)이 건다.
 */
@Repository
@RequiredArgsConstructor
public class DocumentRepository {

    private final JdbcTemplate jdbc;

    /** 같은 source_uri 의 기존 문서 삭제 (조각은 ON DELETE CASCADE 로 같이). 재등록 = 교체 */
    public int deleteBySourceUri(String sourceUri) {
        return jdbc.update("DELETE FROM support.document WHERE source_uri = ?", sourceUri);
    }

    public long insertDocument(SourceDocument doc) {
        Long id = jdbc.queryForObject(
                "INSERT INTO support.document (title, access_role, source_uri) VALUES (?, ?, ?) RETURNING id",
                Long.class, doc.title(), doc.accessRole(), doc.sourceUri());
        if (id == null) throw new IllegalStateException("document id 가 없습니다");
        return id;
    }

    /** 조각 + 벡터를 한 번에(batch) */
    public void insertChunks(long documentId, List<Chunk> chunks, List<float[]> vectors, String embeddingModel) {
        List<Object[]> rows = new ArrayList<>(chunks.size());
        for (int i = 0; i < chunks.size(); i++) {
            Chunk c = chunks.get(i);
            rows.add(new Object[]{documentId, c.index(), c.section(), c.content(), toPgVector(vectors.get(i)), embeddingModel});
        }
        jdbc.batchUpdate("""
                INSERT INTO support.document_chunk (document_id, chunk_index, section, content, embedding, embedding_model)
                VALUES (?, ?, ?, ?, ?::vector, ?)
                """, rows);
    }

    public List<DocumentDto.Summary> findAll() {
        return jdbc.query("""
                SELECT d.id, d.title, d.access_role, d.source_uri,
                       count(c.id) AS chunk_count, max(c.embedding_model) AS embedding_model
                  FROM support.document d
                  LEFT JOIN support.document_chunk c ON c.document_id = d.id
                 GROUP BY d.id
                 ORDER BY d.id
                """, (rs, n) -> new DocumentDto.Summary(rs.getLong("id"), rs.getString("title"), rs.getString("access_role"),
                rs.getString("source_uri"), rs.getInt("chunk_count"), rs.getString("embedding_model")));
    }

    /** float[] → "[0.1,0.2,...]" (pgvector 입력 형식). step07 검색(DocumentRetriever)도 같은 변환을 쓴다 */
    public static String toPgVector(float[] v) {
        StringBuilder sb = new StringBuilder(v.length * 12).append('[');
        for (int i = 0; i < v.length; i++) {
            if (i > 0) sb.append(',');
            sb.append(v[i]);
        }
        return sb.append(']').toString();
    }
}
