"""Step07 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것."""

import pytest

from step07.rrf import Hit, rrf_merge


def h(chunk_id: int, score: float = 0.5) -> Hit:
    return Hit(chunk_id, f"조각{chunk_id}", score)


def test_두_목록_모두에_있는_조각이_위로():
    vector = [h(1, 0.9), h(2, 0.8), h(3, 0.7)]
    keyword = [h(3, 0.1), h(4, 0.05)]
    merged = rrf_merge([vector, keyword], k=4)
    assert [x.chunk_id for x in merged] == [3, 1, 2, 4]    # 3 = 1/63 + 1/61 이 1 = 1/61 보다 크다


def test_점수는_순위로만_계산한다():
    merged = rrf_merge([[h(1, 0.99), h(2, 0.01)], [h(2, 100.0)]], k=4)
    assert merged[0].chunk_id == 2
    assert merged[0].score == pytest.approx(1 / 62 + 1 / 61)   # 원래 점수(0.01, 100.0)는 안 쓴다
    assert merged[1].score == pytest.approx(1 / 61)


def test_한쪽_목록에만_있으면_그_순서_그대로():
    merged = rrf_merge([[], [h(7), h(8), h(9)]], k=4)
    assert [x.chunk_id for x in merged] == [7, 8, 9]


def test_빈_목록이면_빈_결과():
    assert rrf_merge([[], []]) == []
    assert rrf_merge([]) == []


def test_k_개로_자른다():
    merged = rrf_merge([[h(i) for i in range(1, 11)]], k=3)
    assert [x.chunk_id for x in merged] == [1, 2, 3]


def test_동점이면_먼저_들어온_순서():
    # 1 과 3 은 둘 다 각 목록 1위 (1/61), 2 와 4 는 둘 다 2위 (1/62)
    merged = rrf_merge([[h(1), h(2)], [h(3), h(4)]], k=4)
    assert [x.chunk_id for x in merged] == [1, 3, 2, 4]


def test_rrf_k_를_바꾸면_점수가_바뀐다():
    merged = rrf_merge([[h(1)]], k=1, rrf_k=0)
    assert merged[0].score == pytest.approx(1.0)
