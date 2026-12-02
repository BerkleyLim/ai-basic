"""실습 03-2: softmax 와 causal mask 를 직접 채워 어텐션 완성하기
정답본. 먼저 ../ex02_attention.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/03-deep-learning/practice/solutions/ex02_attention.py)

할 일: TODO 3곳을 채운다.
막히면: 90-extra/03-deep-learning/03_attention.py 의 softmax(), attention() 참고
정답: 90-extra/03-deep-learning/practice/solutions/ex02_attention.py
실행: python 90-extra/03-deep-learning/practice/ex02_attention.py

성공 기준: 각 행의 합이 1.00 이고, causal 버전은 대각선 위가 전부 0.00

예제와 같은 설정: 토큰 5개(환불 해주세요 주문 취소 부탁), seed 7, 임베딩 16차원, W 표준편차 1/√16 = 0.25.
  → 가중치 표가 03_attention.py 의 [1] 마스크 없음, [2] causal mask 표와 같은 숫자로 나온다 (출력 모양만 다름).

기대 결과 (정답본 실행 값)
  - 마스크 없음 첫 행(환불): 0.22 0.08 0.28 0.14 0.29
  - causal 둘째 행(해주세요): 0.92 0.08 0 0 0, 마지막 행(부탁)은 마스크 없음과 같은 0.30 0.15 0.19 0.26 0.10
  - 행 합 모두 1, 대각선 위가 모두 0 인가? True
"""

import sys

import numpy as np

np.set_printoptions(precision=2, suppress=True)
rng = np.random.default_rng(7)
TOKENS = ["환불", "해주세요", "주문", "취소", "부탁"]   # 03_attention.py 와 같은 토큰
E = rng.normal(0, 1, (len(TOKENS), 16))
W_q, W_k, W_v = (rng.normal(0, 0.25, (16, 8)) for _ in range(3))


def softmax(z: np.ndarray):
    # TODO 1: 행마다 softmax. 힌트: z 에서 행별 최댓값을 빼고 → np.exp → 행 합으로 나누기 (axis=-1, keepdims=True)
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def causal_mask(n: int):
    # TODO 2: (n, n) bool 행렬. 대각선 위(미래)만 True. 힌트: np.triu(np.ones((n, n), dtype=bool), k=1)
    return np.triu(np.ones((n, n), dtype=bool), k=1)


def attention(Q, K, V, causal=False):
    scores = Q @ K.T / np.sqrt(Q.shape[-1])
    if causal:
        mask = causal_mask(len(Q))
        if mask is None:
            return None, None
        # TODO 3: mask 가 True 인 칸을 -np.inf 로 바꾸기. 힌트: np.where(mask, -np.inf, scores)
        scores = np.where(mask, -np.inf, scores)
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

# 도전: 마지막 토큰 '부탁' 하나만 Query 로 두고 (Q[-1:]), K/V 는 전체로 계산해 보기.
#       → 결과가 위 causal 표의 마지막 행과 같다. 이것이 생성 단계에서 KV 캐시를 쓰는 방식이다.
