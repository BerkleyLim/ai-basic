"""
01. NumPy 기초: 벡터 · 행렬 · 브로드캐스팅 · 내적 → 임베딩 유사도

배우는 것
- 벡터(1차원 배열)와 행렬(2차원 배열), shape 읽는 법. Java 의 double[] / double[][] 와 같다.
- 브로드캐스팅: 모양이 다른 배열끼리 for 문 없이 계산하기
- 내적(dot product) → 코사인 유사도 = "길이를 1로 맞춘(정규화한) 벡터의 내적"
  → RAG 에서 "질문과 비슷한 문서 찾기" 가 바로 이 계산이다 (pgvector 의 <=> 연산자).
- 벡터화(vectorization): for 루프 대신 배열 연산 한 번 → 수십 배 빠르다.

준비: conda activate ai-basic
실행: python 90-extra/01-data/01_numpy_basics.py
"""

import time

import numpy as np

np.set_printoptions(precision=3, suppress=True)


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


# ── 1. 벡터와 행렬, shape ────────────────────────────────────────────────────
title("1. 벡터와 행렬, shape")

# Java: double[] latency = {820, 910, 1500};
latency = np.array([820, 910, 1500])
print("벡터        :", latency, "shape =", latency.shape, "→ 원소 3개짜리 1차원")

# Java: double[][] m = {{...}, {...}};  행 = 요청 1건, 열 = (지연ms, 입력토큰, 출력토큰)
requests = np.array([
    [820, 400, 220],
    [910, 1800, 300],
    [300, 250, 10],
    [1500, 1900, 310],
])
print("행렬 shape  :", requests.shape, "→ (행 4개=요청 4건, 열 3개=특징 3개). ML 에서 X 는 늘 이 모양")
print("열 평균     :", requests.mean(axis=0), "→ axis=0 은 '위아래로(행들을) 접어서' 열마다 하나")
print("행 합계     :", requests.sum(axis=1), "→ axis=1 은 '옆으로 접어서' 행마다 하나")
print("두 번째 열  :", requests[:, 1], "→ [:, 1] = 모든 행의 1번 열 (입력 토큰만)")
print("조건 필터   :", requests[requests[:, 0] > 900], "→ 지연 900ms 초과 요청만 (SQL WHERE)")

# ── 2. 브로드캐스팅 ──────────────────────────────────────────────────────────
title("2. 브로드캐스팅: 모양이 달라도 알아서 늘려서 계산")

ms = np.array([820, 910, 1500])
print("ms / 1000   :", ms / 1000, "→ 스칼라 하나가 원소 3개에 각각 적용 (for 문 없음)")

# 열마다 다른 단가: (4,3) 행렬 × (3,) 벡터 → 각 행에 같은 벡터가 곱해진다
weights = np.array([0.0, 0.001, 0.002])  # 지연은 비용 0, 입력 토큰 0.001, 출력 토큰 0.002 (가상 단가)
cost = requests * weights
print("요청별 비용 :\n", cost, "\n→ (4,3) * (3,) = (4,3). 작은 쪽이 행 개수만큼 '복사된 것처럼' 계산")

# 표준화(평균 0, 표준편차 1): ML 전처리에서 매일 쓰는 브로드캐스팅
z = (requests - requests.mean(axis=0)) / requests.std(axis=0)
print("표준화 후 열 평균:", z.mean(axis=0), "→ 0 이면 성공. 단위가 다른 특징(ms, 토큰)을 같은 눈금으로 맞춘다")

# ── 3. 내적 → 코사인 유사도 ─────────────────────────────────────────────────
title("3. 내적 → 코사인 유사도 (임베딩 검색의 정체)")

# 진짜 임베딩은 768~1024 차원이지만, 눈으로 보려고 3차원으로 만든 가짜 임베딩.
# 각 차원의 의미(가정): [환불/돈, 배송/택배, 계정/로그인]
docs = {
    "FAQ: 환불은 결제 취소 후 3영업일": np.array([0.9, 0.1, 0.0]),
    "FAQ: 배송 조회는 송장번호로":       np.array([0.1, 0.95, 0.0]),
    "FAQ: 비밀번호 재설정 방법":         np.array([0.0, 0.05, 0.9]),
    "FAQ: 배송 지연 시 환불 기준":       np.array([0.6, 0.6, 0.0]),
}
query_text = "택배가 안 와서 돈 돌려받고 싶어요"
query = np.array([0.5, 0.7, 0.05])

a, b = query, docs["FAQ: 배송 조회는 송장번호로"]
print("내적 a·b    =", round(float(a @ b), 3), " (= Σ a_i*b_i, Java 라면 for 문으로 곱해서 더하기)")
print("길이 |a|    =", round(float(np.linalg.norm(a)), 3), " (= sqrt(a·a))")
cos = (a @ b) / (np.linalg.norm(a) * np.linalg.norm(b))
print("코사인 유사도 =", round(float(cos), 3), " → 1 에 가까울수록 같은 방향(비슷한 의미)")

# 핵심: 미리 길이를 1로 정규화해 두면 코사인 = 내적 하나. 벡터 DB 가 저장할 때 정규화하는 이유.
names = list(docs)
D = np.array([docs[n] for n in names])               # (문서 4개, 3차원)
D_norm = D / np.linalg.norm(D, axis=1, keepdims=True)  # 행마다 길이 1로 (브로드캐스팅)
q_norm = query / np.linalg.norm(query)
scores = D_norm @ q_norm                               # (4,3) @ (3,) = (4,)  문서 4개 점수가 한 번에
print(f"\n질문: '{query_text}'")
for i in np.argsort(-scores):                          # 점수 높은 순 (ORDER BY score DESC)
    print(f"  {scores[i]:.3f}  {names[i]}")
print("→ '배송 지연 시 환불 기준' 이 1등: 질문이 배송+환불 둘 다라서. 이게 RAG 검색 top-k 의 전부다")
print("→ 정규화 벡터의 내적 == 코사인:", np.allclose(scores, [(query @ d) / (np.linalg.norm(query) * np.linalg.norm(d)) for d in D]))

# ── 4. 벡터화 속도: for 루프 vs NumPy ───────────────────────────────────────
title("4. 속도: for 루프 vs NumPy (100만 개 합계)")

rng = np.random.default_rng(42)
values = rng.uniform(100, 3000, 1_000_000)  # 지연 100만 건 (ms)
values_list = values.tolist()               # 파이썬 리스트 (Java 의 List<Double> 비슷)

t0 = time.perf_counter()
total = 0.0
for v in values_list:                       # Java 의 for (double v : list) total += v;
    total += v
t_loop = time.perf_counter() - t0

t0 = time.perf_counter()
total_np = values.sum()                     # C 로 짠 루프가 연속 메모리를 한 번에 훑는다
t_np = time.perf_counter() - t0

print(f"for 루프 : {t_loop * 1000:7.1f} ms   합계 {total:,.0f}")
print(f"numpy    : {t_np * 1000:7.1f} ms   합계 {total_np:,.0f}")
print(f"→ 약 {t_loop / t_np:.0f}배 빠름. 파이썬 for 는 원소마다 객체를 다루지만 numpy 는 double[] 를 C 루프로 돈다.")
print("  Java 는 JIT 덕에 for 도 빠르지만, 파이썬에서는 '루프를 쓰지 말고 배열 연산으로' 가 기본 규칙.")
print("  GPU 가 LLM 을 빠르게 돌리는 것도 같은 원리: 거대한 행렬 곱을 한 번에 병렬로.")
