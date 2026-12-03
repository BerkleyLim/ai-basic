"""Step07 실습: RRF (Reciprocal Rank Fusion) — 벡터 검색과 키워드 검색 결과를 **순위로** 합치기

배경: 하이브리드 검색은 의미 검색(벡터 유사도 0~1)과 키워드 검색(ts_rank)을 같이 쓴다.
      두 점수는 단위가 달라서 그냥 더하면 안 된다 → 점수 대신 **순위**만 쓴다.
규칙: score = Σ 1 / (rrf_k + 순위)   (순위는 1부터, rrf_k 기본 60)
      - 같은 조각(chunk_id)이 두 목록에 다 있으면 점수를 더한다 → 위로 올라간다
      - 점수 내림차순 상위 k 개
      - 동점이면 **먼저 들어온 순서** 유지 (첫 번째 목록의 1위가 두 번째 목록의 1위보다 앞)

할 일: TODO 를 채워서 tests/test_step07_rrf.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step07_rrf.py
막히면: solutions/step07/rrf.py
완성본: python/support-assistant/app/rag/retriever.py 의 rrf_merge
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    title: str
    score: float = 0.0   # 입력: 각 검색의 점수 (RRF 에서는 안 쓴다) / 출력: RRF 점수


def rrf_merge(result_lists: list[list[Hit]], k: int = 4, rrf_k: int = 60) -> list[Hit]:
    # TODO 1: chunk_id → Hit 를 모을 dict 를 만든다 (Python dict 는 넣은 순서를 기억한다 = LinkedHashMap)
    # TODO 2: 목록마다 enumerate(results, start=1) 로 순위를 매기고, 1 / (rrf_k + 순위) 를 그 조각 점수에 더한다
    #         (frozen dataclass 라 값을 바꿀 수 없다 → dataclasses.replace(hit, score=새 점수))
    # TODO 3: 점수 내림차순으로 정렬해서 앞 k 개 (sorted(..., reverse=True) 는 동점일 때 원래 순서를 지킨다)
    raise NotImplementedError("TODO")
