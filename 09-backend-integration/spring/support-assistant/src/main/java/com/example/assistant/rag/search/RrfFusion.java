package com.example.assistant.rag.search;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * RRF (Reciprocal Rank Fusion) — 여러 검색 결과 목록을 <b>순위</b>로 합친다 (step07, 순수 함수).
 * 원본: 04-rag/retriever.py 의 hybrid_search. spring/practice step07 의 실습 대상.
 *
 *   score(조각) = Σ 1 / (rrfK + 그 목록에서의 순위)     순위는 1부터
 *
 * 왜 순위인가: 벡터 점수(0~1 유사도)와 키워드 점수(ts_rank, 0.06 같은 작은 수)는 단위가 달라서 더하면
 * 한쪽이 묻힌다. 순위만 쓰면 단위 문제가 없고, 두 목록 모두에서 위에 있는 조각이 자연스럽게 1등이 된다.
 * rrfK(보통 60)는 1등과 2등의 점수 차를 완만하게 만드는 상수.
 *
 * 같은 조각(chunkId)은 하나로 합친다. 동점이면 <b>먼저 들어온 순서</b> 유지 (Python dict 순서 + sorted 안정 정렬과 같게).
 */
public final class RrfFusion {

    private RrfFusion() {
    }

    public static List<SearchHit> fuse(List<List<SearchHit>> rankings, int k, int rrfK) {
        Map<Long, SearchHit> first = new LinkedHashMap<>();   // 처음 본 조각 (입력 순서 유지)
        Map<Long, Double> scores = new LinkedHashMap<>();
        for (List<SearchHit> ranking : rankings) {
            for (int i = 0; i < ranking.size(); i++) {
                SearchHit hit = ranking.get(i);
                int rank = i + 1;
                first.putIfAbsent(hit.chunkId(), hit);
                scores.merge(hit.chunkId(), 1.0 / (rrfK + rank), Double::sum);
            }
        }
        List<SearchHit> fused = new ArrayList<>(first.size());
        first.forEach((id, hit) -> fused.add(hit.withScore(scores.get(id))));
        // List.sort 는 안정 정렬 → 동점이면 먼저 들어온 순서 그대로
        fused.sort((a, b) -> Double.compare(b.score(), a.score()));
        return List.copyOf(fused.subList(0, Math.min(k, fused.size())));
    }
}
