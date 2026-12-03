package com.example.assistant.rag.search;

import com.example.assistant.rag.document.DocumentRepository;
import com.example.assistant.rag.embedding.EmbeddingClient;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

import java.sql.Array;
import java.sql.PreparedStatement;
import java.util.List;

/**
 * 문서 검색기 (step07) = Spring 의 Repository 자리. 원본: 04-rag/retriever.py
 *
 *   vectorSearch  : 의미 검색 (pgvector <=> 코사인 거리)
 *   keywordSearch : 키워드 검색 (PostgreSQL full-text, 'simple' = 띄어쓰기 단위)
 *   hybridSearch  : 둘을 RRF 로 합침 (RAG 의 기본 구성)
 *
 * <b>모든 검색 SQL 에 권한 필터 WHERE d.access_role = ANY(?)</b> 가 들어 있다 (DESIGN 1).
 * 볼 수 없는 문서는 LLM 입력 후보에 아예 올라오지 않는다. 프롬프트에 "내부 문서는 쓰지 마" 라고 부탁하는 것과 다르다.
 *
 * 트랜잭션: 조회만 하고, 임베딩(외부 호출)이 섞여 있으므로 트랜잭션을 걸지 않는다 (SQL 한 줄씩 autocommit).
 */
@Slf4j
@Repository
public class DocumentRetriever {

    public static final int DEFAULT_RRF_K = 60;

    private static final String VECTOR_SQL = """
            SELECT c.id AS chunk_id, d.id AS document_id, d.title, c.section, d.source_uri, c.content,
                   1 - (c.embedding <=> ?::vector) AS score
              FROM support.document_chunk c
              JOIN support.document d ON d.id = c.document_id
             WHERE d.access_role = ANY(?)
             ORDER BY c.embedding <=> ?::vector
             LIMIT ?
            """;

    // tsquery 는 사용자 입력에서 나온다 → 반드시 ? 로 바인딩 (문자열 이어 붙이기 금지)
    // ORDER BY 의 c.id 는 ts_rank 동점일 때 순서를 고정하려고 (Python 원본에는 없음 — 결과가 매번 같게)
    private static final String KEYWORD_SQL = """
            SELECT c.id AS chunk_id, d.id AS document_id, d.title, c.section, d.source_uri, c.content,
                   ts_rank(c.content_tsv, query) AS score
              FROM support.document_chunk c
              JOIN support.document d ON d.id = c.document_id,
                   to_tsquery('simple', ?) AS query
             WHERE d.access_role = ANY(?) AND c.content_tsv @@ query
             ORDER BY score DESC, c.id
             LIMIT ?
            """;

    private static final RowMapper<SearchHit> HIT = (rs, n) -> new SearchHit(rs.getLong("chunk_id"),
            rs.getLong("document_id"), rs.getString("title"), rs.getString("section"), rs.getString("source_uri"),
            rs.getString("content"), rs.getDouble("score"));

    private final JdbcTemplate jdbc;
    private final EmbeddingClient embeddingClient;

    public DocumentRetriever(JdbcTemplate jdbc, EmbeddingClient embeddingClient) {
        this.jdbc = jdbc;
        this.embeddingClient = embeddingClient;
    }

    /** 질문 임베딩 (문서와 같은 모델). 실패하면 검색 실패(503, stage=search) */
    public float[] embed(String query) {
        try {
            return embeddingClient.embed(List.of(query)).getFirst();
        } catch (RuntimeException e) {
            throw new SearchUnavailableException("문서 검색 실패 (질문 임베딩): " + e.getMessage(), e);
        }
    }

    public List<SearchHit> vectorSearch(float[] queryVector, List<String> roles, int k) {
        String q = DocumentRepository.toPgVector(queryVector);   // step06 저장 때와 같은 변환
        return query(VECTOR_SQL, (ps, roleArray) -> {
            ps.setString(1, q);
            ps.setArray(2, roleArray);
            ps.setString(3, q);
            ps.setInt(4, k);
        }, roles);
    }

    public List<SearchHit> keywordSearch(String query, List<String> roles, int k) {
        String tsquery = KeywordQuery.tsquery(query);
        if (tsquery == null) return List.of();
        return query(KEYWORD_SQL, (ps, roleArray) -> {
            ps.setString(1, tsquery);
            ps.setArray(2, roleArray);
            ps.setInt(3, k);
        }, roles);
    }

    /** 질문 임베딩 1번 → vector(k*2) + keyword(k*2) → RRF → 상위 k */
    public List<SearchHit> hybridSearch(String query, List<String> roles, int k) {
        return hybridSearch(query, embed(query), roles, k);
    }

    /** 이미 만든 질문 벡터로 (같은 질문을 권한만 바꿔 두 번 검색할 때 임베딩을 한 번만 하려고) */
    public List<SearchHit> hybridSearch(String query, float[] queryVector, List<String> roles, int k) {
        long started = System.currentTimeMillis();
        List<SearchHit> vector = vectorSearch(queryVector, roles, k * 2);
        List<SearchHit> keyword = keywordSearch(query, roles, k * 2);
        List<SearchHit> fused = RrfFusion.fuse(List.of(vector, keyword), k, DEFAULT_RRF_K);
        log.info("search roles={} k={} vector={} keyword={} fused={} ms={}", roles, k, vector.size(), keyword.size(),
                fused.size(), System.currentTimeMillis() - started);
        return fused;
    }

    @FunctionalInterface
    private interface Binder {
        void bind(PreparedStatement ps, Array roles) throws java.sql.SQLException;
    }

    private List<SearchHit> query(String sql, Binder binder, List<String> roles) {
        try {
            return jdbc.query(con -> {
                PreparedStatement ps = con.prepareStatement(sql);
                binder.bind(ps, con.createArrayOf("text", roles.toArray()));   // text[] 로 바인딩 → ANY(?)
                return ps;
            }, HIT);
        } catch (DataAccessException e) {
            throw new SearchUnavailableException("문서 검색 실패 (DB): " + e.getMessage(), e);
        }
    }
}
