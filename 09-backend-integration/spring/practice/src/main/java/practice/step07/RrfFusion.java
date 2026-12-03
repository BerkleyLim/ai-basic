package practice.step07;

import java.util.List;

/**
 * Step07 실습: 하이브리드 검색의 RRF (Reciprocal Rank Fusion) 합치기
 *
 * 배경: 벡터 검색 점수(0~1 유사도)와 키워드 검색 점수(ts_rank, 0.06 같은 작은 수)는 단위가 달라서 더하면 안 된다.
 *       그래서 점수 대신 <b>순위</b>로 합친다.   score(조각) = Σ 1 / (rrfK + 순위)   순위는 1부터
 * 원본: 04-rag/retriever.py 의 hybrid_search. 완성본: spring/support-assistant/.../rag/search/RrfFusion.java
 *
 * 할 일: TODO 를 채워서 RrfFusionTest 를 전부 초록으로.   ./gradlew test --tests "*step07*"
 * 막히면: solutions/step07/RrfFusion.java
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
        // TODO 1: 목록마다 순위(1부터)를 매기며 chunkId 별로 1.0 / (rrfK + 순위) 를 더한다
        //         같은 조각은 하나로 (처음 본 Hit 을 대표로). 처음 본 순서를 기억할 것 → LinkedHashMap

        // TODO 2: 대표 Hit 의 score 를 합친 RRF 점수로 바꾼 새 Hit 목록을 만든다

        // TODO 3: 점수 내림차순 정렬 (동점이면 먼저 들어온 순서 — List.sort 는 안정 정렬) → 앞에서 k 개
        throw new UnsupportedOperationException("TODO");
    }
}
