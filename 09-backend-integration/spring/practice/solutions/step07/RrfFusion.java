package practice.step07;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * [정답] Step07 실습: 하이브리드 검색의 RRF (Reciprocal Rank Fusion) 합치기
 *
 * 배경: 벡터 검색 점수(0~1 유사도)와 키워드 검색 점수(ts_rank, 0.06 같은 작은 수)는 단위가 달라서 더하면 안 된다.
 *       그래서 점수 대신 <b>순위</b>로 합친다.   score(조각) = Σ 1 / (rrfK + 순위)   순위는 1부터
 * 원본: 04-rag/retriever.py 의 hybrid_search. 완성본: spring/support-assistant/.../rag/search/RrfFusion.java
 *
 * 할 일: TODO 를 채워서 RrfFusionTest 를 전부 초록으로.   ./gradlew test --tests "*step07*"
 */
public final class RrfFusion {

    /** 검색 결과 한 줄. chunkId 가 같으면 같은 조각 */
    public record Hit(long chunkId, String label, double score) {
    }

    private RrfFusion() {
    }

    /**
     * @param rankings 검색 결과 목록들 (각각 이미 1위부터 정렬됨. 보통 [벡터 결과, 키워드 결과])
     * @param k        돌려줄 개수
     * @param rrfK     순위 완충 상수 (보통 60)
     * @return RRF 점수 내림차순 상위 k 개. score 는 RRF 점수로 바꿔서. 동점이면 먼저 들어온 순서
     */
    public static List<Hit> fuse(List<List<Hit>> rankings, int k, int rrfK) {
        Map<Long, Hit> first = new LinkedHashMap<>();   // 처음 본 순서 유지
        Map<Long, Double> scores = new LinkedHashMap<>();
        for (List<Hit> ranking : rankings) {
            for (int i = 0; i < ranking.size(); i++) {
                Hit hit = ranking.get(i);
                first.putIfAbsent(hit.chunkId(), hit);
                scores.merge(hit.chunkId(), 1.0 / (rrfK + i + 1), Double::sum);
            }
        }
        List<Hit> fused = new ArrayList<>();
        first.forEach((id, hit) -> fused.add(new Hit(id, hit.label(), scores.get(id))));
        fused.sort((a, b) -> Double.compare(b.score(), a.score()));   // List.sort = 안정 정렬 → 동점은 들어온 순서
        return List.copyOf(fused.subList(0, Math.min(k, fused.size())));
    }
}
