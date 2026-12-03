package com.example.assistant.rag.search;

import com.example.assistant.rag.embedding.EmbeddingClient;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

import java.sql.Connection;
import java.util.Arrays;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.mockito.Mockito.mock;

/**
 * step07: 권한 필터가 <b>SQL 안에서</b> 걸리는지 실제 DB(:5433, step06 샘플 등록 상태)로 확인. Ollama 는 필요 없다.
 *
 * 질문 벡터 대신 <b>내부(admin) 문서 조각의 벡터 자체</b>로 검색한다 = 내부 문서가 1등이 될 수밖에 없는 최악의 질문.
 * 그래도 agent 로 검색하면 내부 문서가 절대 나오면 안 된다.
 * DB 가 없거나 내부 문서가 등록돼 있지 않으면 건너뛴다 (skip).
 */
class DocumentRetrieverIntegrationTest {

    private static JdbcTemplate jdbc;
    private static DocumentRetriever retriever;

    @BeforeAll
    static void connect() {
        DriverManagerDataSource ds = new DriverManagerDataSource("jdbc:postgresql://localhost:5433/ai_basic", "ai", "ai");
        boolean up;
        try (Connection ignored = ds.getConnection()) {
            up = true;
        } catch (Exception e) {
            up = false;
        }
        assumeTrue(up, "PostgreSQL(:5433) 이 떠 있지 않아 건너뜀");
        jdbc = new JdbcTemplate(ds);
        Integer admins = jdbc.queryForObject("""
                SELECT count(*) FROM support.document_chunk c JOIN support.document d ON d.id = c.document_id
                 WHERE d.access_role = 'admin'""", Integer.class);
        assumeTrue(admins != null && admins > 0, "내부 문서가 없어 건너뜀 (POST /documents/sample 로 등록)");
        retriever = new DocumentRetriever(jdbc, mock(EmbeddingClient.class));
    }

    private static float[] adminChunkVector() {
        String text = jdbc.queryForObject("""
                SELECT c.embedding::text FROM support.document_chunk c JOIN support.document d ON d.id = c.document_id
                 WHERE d.access_role = 'admin' ORDER BY c.id LIMIT 1""", String.class);
        String[] parts = text.substring(1, text.length() - 1).split(",");
        float[] v = new float[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Float.parseFloat(parts[i]);
        return v;
    }

    private static String adminChunkWords() {
        return jdbc.queryForObject("""
                SELECT c.content FROM support.document_chunk c JOIN support.document d ON d.id = c.document_id
                 WHERE d.access_role = 'admin' ORDER BY c.id LIMIT 1""", String.class);
    }

    private static List<String> roles(List<SearchHit> hits) {
        return hits.stream().map(h -> jdbc.queryForObject("SELECT access_role FROM support.document WHERE id = ?",
                String.class, h.documentId())).toList();
    }

    @Test
    void agent_로_검색하면_내부_문서가_절대_안_나온다_admin_이면_나온다() {
        float[] v = adminChunkVector();
        String words = adminChunkWords();

        List<SearchHit> agentVector = retriever.vectorSearch(v, List.of("agent"), 20);
        List<SearchHit> agentKeyword = retriever.keywordSearch(words, List.of("agent"), 20);
        List<SearchHit> agentHybrid = retriever.hybridSearch(words, v, List.of("agent"), 10);

        assertThat(agentVector).isNotEmpty();
        assertThat(roles(agentVector)).containsOnly("agent");
        assertThat(roles(agentKeyword)).doesNotContain("admin");
        assertThat(roles(agentHybrid)).containsOnly("agent");

        List<SearchHit> adminVector = retriever.vectorSearch(v, List.of("agent", "admin"), 3);
        assertThat(roles(adminVector).getFirst()).isEqualTo("admin");      // 자기 자신 → 1등
        assertThat(adminVector.getFirst().score()).isGreaterThan(0.999);   // 1 - 거리 0
        assertThat(Arrays.asList(roles(retriever.keywordSearch(words, List.of("admin"), 5)).toArray())).containsOnly("admin");
    }
}
