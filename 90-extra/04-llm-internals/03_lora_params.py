"""
04-03. LoRA 는 왜 가벼운가 — 파라미터 수 계산 + numpy 로 A·B 만 학습해 보기

배우는 것
- 전체 파인튜닝 = 큰 행렬 W 의 숫자를 전부 고친다 (4096×4096 = 1,677만 개).
- LoRA = W 는 얼려 두고(그대로), 옆에 작은 행렬 두 개 B(d×r) · A(r×d) 를 붙여서 그것만 학습한다.
  새 가중치 = W + B·A.  r(rank) 이 4~64 정도라 학습할 숫자가 1% 안팎이다.
- 학습 결과물(어댑터)은 수십 MB. 원본 모델(수 GB)은 그대로 두고 어댑터만 갈아 끼운다.
  Java 비유: 원본 jar 는 건드리지 않고 설정 프로파일/플러그인 jar 만 바꿔 끼우는 것.

준비: conda activate ai-basic
실행: python 90-extra/04-llm-internals/03_lora_params.py
"""

import numpy as np

# ── 1. 선형층 하나 기준 파라미터 수 ─────────────────────────────────────────
D = 4096
full = D * D
print("=" * 72)
print(f"1. hidden {D} 선형층 하나 (W: {D}×{D})")
print("=" * 72)
print(f"전체 파인튜닝: {full:>12,}개 (100%)")
for r in (4, 8, 16, 64):
    lora = r * D + D * r    # A: r×D, B: D×r
    print(f"LoRA rank {r:<3}: {lora:>12,}개 ({lora / full:6.2%})   = A({r}×{D}) + B({D}×{r})")
print("→ 볼 것: rank 16 이어도 학습할 숫자가 1% 도 안 된다. 그래서 GPU 한 장으로도 파인튜닝이 가능해진다.\n")

# ── 2. numpy 로 작은 LoRA 학습 데모 ─────────────────────────────────────────
print("=" * 72)
print("2. 데모: 고정된 W(64×64) 에 대해, 목표 W' = W + ΔW(rank 4) 를 A·B 만 학습해서 따라가기")
print("=" * 72)
rng = np.random.default_rng(0)
d, true_rank = 64, 4
W = rng.normal(0, 1 / np.sqrt(d), (d, d))                     # 사전학습된 가중치 (얼림)
delta = rng.normal(0, 0.3, (d, true_rank)) @ rng.normal(0, 0.3, (true_rank, d))  # "우리 업무에 맞게" 바뀌어야 할 부분
W_target = W + delta
X = rng.normal(0, 1, (512, d))                                 # 학습 입력
Y = X @ W_target.T                                             # 정답 출력 (목표 모델이 내는 값)


def train_lora(r: int, steps: int = 300, lr: float = 0.05, log: bool = False) -> float:
    A = rng.normal(0, 0.1, (r, d))     # A 는 작은 랜덤
    B = np.zeros((d, r))               # B 는 0 → 처음엔 W 그대로(원본 모델과 똑같이 동작)
    n = len(X)
    for step in range(1, steps + 1):
        pred = X @ (W + B @ A).T       # W 는 매번 그대로 쓰기만 한다 (업데이트 X)
        err = pred - Y
        loss = np.mean(err ** 2)
        if log and step in (1, 5, 10, 20, 50, 100, 300):
            print(f"  step {step:4d}  손실 {loss:.5f}")
        G = 2 * err.T @ X / (n * d)    # ∂loss/∂(B·A), (d, d)
        grad_B = G @ A.T               # 연쇄법칙: 책임을 B 와 A 로 나눈다
        grad_A = B.T @ G
        B -= lr * grad_B * d
        A -= lr * grad_A * d
    return float(np.mean((X @ (W + B @ A).T - Y) ** 2))


base_loss = float(np.mean((X @ W.T - Y) ** 2))
print(f"원본 W 그대로 쓸 때 손실: {base_loss:.5f}  (= 아직 우리 업무에 안 맞춘 상태)")
print(f"[LoRA rank 4 학습 — 학습하는 숫자 {2 * 4 * d}개 / 전체 {d * d}개]")
final4 = train_lora(4, log=True)
final1 = train_lora(1)
final8 = train_lora(8)
print(f"최종 손실  rank 1: {final1:.5f}   rank 4: {final4:.5f}   rank 8: {final8:.5f}")
print("→ 볼 것: W 는 한 번도 안 바꿨는데 손실이 거의 0 까지 내려간다. 바꿔야 할 변화(ΔW)가 저랭크라서 가능하다.")
print("         rank 가 변화의 복잡도보다 작으면(rank 1) 다 못 따라간다. rank 는 '어댑터 용량' 설정값.\n")

# ── 3. 7B급 모델 전체 기준 어댑터 크기 ──────────────────────────────────────
print("=" * 72)
print("3. 7B급 모델 전체에 LoRA (q_proj, v_proj 에만 적용 가정, 구조값은 대략)")
print("=" * 72)
layers, hidden, kv_dim = 28, 3584, 4 * 128   # 7B급: 28층, hidden 3584, KV 헤드 4 × 128
params_total = 7.6e9
print(f"q_proj: {hidden}→{hidden},  v_proj: {hidden}→{kv_dim} (GQA 라 K/V 출력이 작다),  {layers}층")
for r in (8, 16, 64):
    per_layer = r * (hidden + hidden) + r * (hidden + kv_dim)
    total = per_layer * layers
    print(f"rank {r:<3}: 어댑터 파라미터 {total:>11,}개 ({total / params_total:.3%})  "
          f"→ FP16 파일 약 {total * 2 / 2**20:6.1f} MB   (원본 FP16 약 {params_total * 2 / 2**30:.1f} GB)")
print("→ 볼 것: 어댑터는 수~수십 MB. vLLM 은 원본 하나에 어댑터 여러 개를 얹어 요청마다 골라 쓸 수도 있다(--enable-lora).")
print("         단, LoRA 도 '학습' 이다: 학습 데이터, 평가셋, 버전 관리, 재학습 운영 부담이 생긴다 → README 결정표.")
