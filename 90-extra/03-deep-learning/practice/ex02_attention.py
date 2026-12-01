"""실습 03-2: softmax 와 causal mask 를 직접 채워 어텐션 완성하기

할 일: TODO 3곳을 채운다.
막히면: ../03_attention.py 의 softmax(), attention() (정답 코드)
실행: python 90-extra/03-deep-learning/practice/ex02_attention.py

성공 기준: 각 행의 합이 1.00 이고, causal 버전은 대각선 위가 전부 0.00
"""

import sys

import numpy as np

np.set_printoptions(precision=2, suppress=True)
rng = np.random.default_rng(7)
TOKENS = ["배송", "언제", "와요", "주문번호", "알려주세요"]
E = rng.normal(0, 1, (len(TOKENS), 16))
W_q, W_k, W_v = (rng.normal(0, 0.25, (16, 8)) for _ in range(3))


def softmax(z: np.ndarray):
    # TODO 1: 행마다 softmax. 힌트: z 에서 행별 최댓값을 빼고 → np.exp → 행 합으로 나누기 (axis=-1, keepdims=True)
    return None


def causal_mask(n: int):
    # TODO 2: (n, n) bool 행렬. 대각선 위(미래)만 True. 힌트: np.triu(np.ones((n, n), dtype=bool), k=1)
    return None


def attention(Q, K, V, causal=False):
    scores = Q @ K.T / np.sqrt(Q.shape[-1])
    if causal:
        mask = causal_mask(len(Q))
        if mask is None:
            return None, None
        # TODO 3: mask 가 True 인 칸을 -np.inf 로 바꾸기. 힌트: np.where(mask, -np.inf, scores)
        scores = scores
    weights = softmax(scores)
    if weights is None:
        return None, None
    return weights @ V, weights


Q, K, V = E @ W_q, E @ W_k, E @ W_v
for causal in (False, True):
    _, w = attention(Q, K, V, causal=causal)
    if w is None:
        print("TODO 를 채우세요: softmax() → causal_mask() → mask 적용 순서로")
        sys.exit(0)
    print(f"\n[causal={causal}] 어텐션 가중치 (행 = 질문 토큰, 열 = 참고 토큰)")
    print(w)
    print("행 합:", w.sum(axis=1))
    if causal:
        upper = w[np.triu_indices(len(TOKENS), k=1)]
        print("대각선 위가 모두 0 인가?", np.allclose(upper, 0), "← False 면 TODO 3 확인")

# 도전: 마지막 토큰 '알려주세요' 하나만 Query 로 두고 (Q[-1:]), K/V 는 전체로 계산해 보기.
#       → 결과가 위 causal 표의 마지막 행과 같다. 이것이 생성 단계에서 KV 캐시를 쓰는 방식이다.
