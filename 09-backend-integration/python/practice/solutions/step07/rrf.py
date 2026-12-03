"""[정답] Step07 실습: RRF (Reciprocal Rank Fusion) — 벡터 검색과 키워드 검색 결과를 **순위로** 합치기

규칙: score = Σ 1 / (rrf_k + 순위)   (순위는 1부터, rrf_k 기본 60)
실행 (practice 폴더에서):  PRACTICE_SOLUTIONS=1 python -m pytest tests/test_step07_rrf.py
완성본: python/support-assistant/app/rag/retriever.py 의 rrf_merge
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    title: str
    score: float = 0.0


def rrf_merge(result_lists: list[list[Hit]], k: int = 4, rrf_k: int = 60) -> list[Hit]:
    fused: dict[int, Hit] = {}
    for results in result_lists:
        for rank, hit in enumerate(results, start=1):
            prev = fused.get(hit.chunk_id)
            base = prev.score if prev else 0.0
            fused[hit.chunk_id] = replace(prev or hit, score=base + 1 / (rrf_k + rank))
    return sorted(fused.values(), key=lambda h: h.score, reverse=True)[:k]
