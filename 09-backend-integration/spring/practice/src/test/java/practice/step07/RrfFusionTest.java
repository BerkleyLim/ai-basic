package practice.step07;

import org.junit.jupiter.api.Test;
import practice.step07.RrfFusion.Hit;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/** Step07 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. */
class RrfFusionTest {

    private static Hit hit(long id, double score) {
        return new Hit(id, "조각" + id, score);
    }

    private static List<Long> ids(List<Hit> hits) {
        return hits.stream().map(Hit::chunkId).toList();
    }

    @Test
    void 두_목록_모두에_있는_조각이_위로() {
        List<Hit> vector = List.of(hit(1, 0.9), hit(2, 0.8), hit(3, 0.7));   // 3 은 벡터 3위
        List<Hit> keyword = List.of(hit(3, 0.2), hit(4, 0.1));               // 3 은 키워드 1위

        List<Hit> fused = RrfFusion.fuse(List.of(vector, keyword), 4, 60);

        assertThat(ids(fused)).containsExactly(3L, 1L, 2L, 4L);
        assertThat(fused.getFirst().score()).isCloseTo(1.0 / 63 + 1.0 / 61, within(1e-12));
    }

    @Test
    void 점수는_원래_점수가_아니라_RRF_점수() {
        List<Hit> fused = RrfFusion.fuse(List.of(List.of(hit(1, 0.9), hit(2, 0.5)), List.of()), 4, 60);

        assertThat(ids(fused)).containsExactly(1L, 2L);
        assertThat(fused.get(0).score()).isCloseTo(1.0 / 61, within(1e-12));
        assertThat(fused.get(1).score()).isCloseTo(1.0 / 62, within(1e-12));
        assertThat(fused.get(0).label()).isEqualTo("조각1");
    }

    @Test
    void 빈_목록이면_빈_결과() {
        assertThat(RrfFusion.fuse(List.of(List.of(), List.of()), 4, 60)).isEmpty();
        assertThat(RrfFusion.fuse(List.of(), 4, 60)).isEmpty();
    }

    @Test
    void k_개로_자른다() {
        List<Hit> vector = List.of(hit(1, 0), hit(2, 0), hit(3, 0), hit(4, 0), hit(5, 0));
        List<Hit> keyword = List.of(hit(5, 0));

        assertThat(ids(RrfFusion.fuse(List.of(vector, keyword), 2, 60))).containsExactly(5L, 1L);
    }

    @Test
    void 동점이면_먼저_들어온_순서() {
        // 1 = 벡터 1위, 9 = 키워드 1위 → 둘 다 1/61. 먼저 본 1 이 앞
        List<Hit> fused = RrfFusion.fuse(List.of(List.of(hit(1, 0.1)), List.of(hit(9, 0.9))), 4, 60);

        assertThat(ids(fused)).containsExactly(1L, 9L);
    }

    @Test
    void rrfK_가_작으면_1등_차이가_커진다() {
        List<Hit> fused = RrfFusion.fuse(List.of(List.of(hit(1, 0), hit(2, 0))), 2, 0);

        assertThat(fused.get(0).score()).isCloseTo(1.0, within(1e-12));   // 1/(0+1)
        assertThat(fused.get(1).score()).isCloseTo(0.5, within(1e-12));   // 1/(0+2)
    }
}
