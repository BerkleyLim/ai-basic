"""실습 04-2: 대칭 양자화의 scale 계산과 반올림을 직접 채우기
정답본. 먼저 ../ex02_quantize.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/04-llm-internals/practice/solutions/ex02_quantize.py)

할 일: TODO 2곳을 채운다.
막히면: 90-extra/04-llm-internals/02_quantization.py 의 quantize(), dequantize() 참고
정답: 90-extra/04-llm-internals/practice/solutions/ex02_quantize.py
실행: python 90-extra/04-llm-internals/practice/ex02_quantize.py

성공 기준: INT8 상대오차 약 1%, INT4 는 그보다 훨씬 크고, 그룹 단위 INT4 는 다시 작아진다.

예제와 같은 설정: seed 0, 1024×1024 정규분포(표준편차 0.02), 그룹 32개.
  → 상대오차가 02_quantization.py 1번 표의 '상대오차' 열과 같아야 한다. (예제의 '출력 상대오차' 와 이상치 실험은 실습에 없음)

기대 결과 (정답본 실행 값)
  - INT8 전체 scale 1.13%, INT4 전체 scale 20.60%, INT4 32개 그룹 9.70%  (예제 1번 표와 같음)
"""

import sys

import numpy as np

rng = np.random.default_rng(0)
W = rng.normal(0, 0.02, (1024, 1024)).astype(np.float32)   # 02_quantization.py 와 같은 크기·seed


def quantize(w: np.ndarray, bits: int):
    qmax = 2 ** (bits - 1) - 1                     # INT8 → 127, INT4 → 7
    # TODO 1: scale = 가장 큰 절댓값 / qmax   (힌트: np.abs(w).max(axis=-1, keepdims=True))
    #         axis=-1 로 마지막 축 기준 최댓값을 쓰면, 그룹 단위로 reshape 해서 넘겼을 때 그룹별 scale 이 된다.
    scale = np.abs(w).max(axis=-1, keepdims=True) / qmax
    if scale is None:
        return None, None
    # TODO 2: q = w / scale 을 반올림(np.round)하고 -qmax ~ qmax 로 자르기(np.clip)
    q = np.clip(np.round(w / scale), -qmax, qmax)
    return q, scale


def rel_error(w: np.ndarray, bits: int, group: int | None = None):
    shaped = w if group is None else w.reshape(w.shape[0], -1, group)
    if group is None:
        shaped = w.reshape(1, -1)                  # 행렬 전체를 한 묶음으로 → scale 1개
    q, scale = quantize(shaped, bits)
    if q is None:
        return None
    w_hat = (q * scale).reshape(w.shape)            # 역양자화
    return np.linalg.norm(w - w_hat) / np.linalg.norm(w)


cases = [("INT8 전체 scale", 8, None), ("INT4 전체 scale", 4, None), ("INT4 32개 그룹", 4, 32)]
for label, bits, group in cases:
    err = rel_error(W, bits, group)
    if err is None:
        print("TODO 1, 2 를 채우세요: scale 계산 → 반올림·자르기")
        sys.exit(0)
    print(f"{label:<16} 상대오차 {err:6.2%}")

# 도전: W 에 이상치 하나 (W[0, 0] = 0.6) 를 넣고 다시 돌려 보기. 어느 경우가 가장 크게 나빠지나?
#       (예제 02 의 2번은 이상치 8개를 넣는다 → INT4 전체 scale 94.58%, 그룹 9.77%)
