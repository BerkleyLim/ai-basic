package com.example.assistant.rag.search;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/** step07: RRF 합치기 — score = Σ 1/(rrfK + 순위). 원본 04-rag/retriever.py hybrid_search */
class RrfFusionTest {

    private static SearchHit hit(long id, double score) {
        return new SearchHit(id, 1, "문서", "섹션" + id, "docs/a.md", "내용" + id, score);
    }

    private static List<Long> ids(List<SearchHit> hits) {
        return hits.stream().map(SearchHit::chunkId).toList();
    }

    @Test
    void 두_목록_모두에_있는_조각이_위로() {
        List<SearchHit> vector = List.of(hit(1, 0.9), hit(2, 0.8), hit(3, 0.7));
        List<SearchHit> keyword = List.of(hit(3, 0.2), hit(4, 0.1));

        List<SearchHit> fused = RrfFusion.fuse(List.of(vector, keyword), 4, 60);

        assertThat(ids(fused)).containsExactly(3L, 1L, 2L, 4L);   // 3 = 1/63 + 1/61 가 1등
        assertThat(fused.getFirst().score()).isCloseTo(1.0 / 63 + 1.0 / 61, within(1e-12));
        assertThat(fused.get(1).score()).isCloseTo(1.0 / 61, within(1e-12));   // 원래 점수(0.9)가 아니라 RRF 점수
    }

    @Test
    void 한쪽에만_있으면_그_순위만큼() {
        List<SearchHit> fused = RrfFusion.fuse(List.of(List.of(hit(1, 0.9), hit(2, 0.5)), List.of()), 4, 60);

        assertThat(ids(fused)).containsExactly(1L, 2L);
        assertThat(fused.get(1).score()).isCloseTo(1.0 / 62, within(1e-12));
    }

    @Test
    void 빈_목록이면_빈_결과() {
        assertThat(RrfFusion.fuse(List.of(List.of(), List.of()), 4, 60)).isEmpty();
        assertThat(RrfFusion.fuse(List.of(), 4, 60)).isEmpty();
    }

    @Test
    void k_개로_자른다() {
        List<SearchHit> vector = List.of(hit(1, 0), hit(2, 0), hit(3, 0), hit(4, 0), hit(5, 0));

        assertThat(ids(RrfFusion.fuse(List.of(vector), 2, 60))).containsExactly(1L, 2L);
    }

    @Test
    void 동점이면_먼저_들어온_순서() {
        // 1 = vector 1위, 9 = keyword 1위 → 둘 다 1/61. 먼저 본 1 이 앞 (Python dict 순서 + 안정 정렬)
        List<SearchHit> fused = RrfFusion.fuse(List.of(List.of(hit(1, 0.9)), List.of(hit(9, 0.3))), 4, 60);

        assertThat(ids(fused)).containsExactly(1L, 9L);
        assertThat(fused.get(0).score()).isEqualTo(fused.get(1).score());
    }
}
