"""
03-03. 어텐션(Self-Attention)을 numpy 로 직접 계산하기 + KV 캐시가 왜 생기나

배우는 것
- 어텐션 = 각 토큰이 "다른 토큰을 얼마나 참고할지" 점수를 매기고(가중치), 그 비율로 정보를 섞는 계산.
- Q(Query, 내가 찾는 것) · K(Key, 내가 가진 이름표) · V(Value, 내가 줄 내용) 는 전부 행렬 곱 한 번으로 만든다.
- softmax 를 거친 어텐션 가중치는 각 행의 합이 1 (= "참고 비율").
- causal mask = LLM 은 다음 토큰을 맞혀야 하니 뒤(미래) 토큰을 못 보게 가린다.
- 토큰을 하나씩 생성할 때 앞 토큰들의 K, V 는 변하지 않는다 → 저장해 두고 재사용 = **KV 캐시**.
  그 대신 토큰 수만큼 메모리를 먹는다 → 04 장 GPU 메모리 계산으로 이어진다.

준비: conda activate ai-basic
실행: python 90-extra/03-deep-learning/03_attention.py
결과 그림: 90-extra/03-deep-learning/out/03_attention.png
"""

from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

if any(f.name == "AppleGothic" for f in font_manager.fontManager.ttflist):
    plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

np.set_printoptions(precision=2, suppress=True)
rng = np.random.default_rng(7)

TOKENS = ["환불", "해주세요", "주문", "취소", "부탁"]
D_MODEL = 16   # 임베딩 차원 (실제 7B 모델은 3584 같은 큰 값)
D_HEAD = 8     # 헤드 차원 (실제는 보통 128)

# 임베딩: 토큰 → 숫자 벡터. 실제 모델에선 학습된 표(embedding table)에서 꺼낸다. 여기선 임의값(고정 seed).
E = rng.normal(0, 1, (len(TOKENS), D_MODEL))
# 학습되는 가중치 3개. 실제 LLM 이 학습하는 게 바로 이런 행렬들이다.
W_q = rng.normal(0, 1 / np.sqrt(D_MODEL), (D_MODEL, D_HEAD))
W_k = rng.normal(0, 1 / np.sqrt(D_MODEL), (D_MODEL, D_HEAD))
W_v = rng.normal(0, 1 / np.sqrt(D_MODEL), (D_MODEL, D_HEAD))


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=-1, keepdims=True)   # 큰 수 오버플로 방지 (결과는 같다)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def attention(Q: np.ndarray, K: np.ndarray, V: np.ndarray, causal: bool = False):
    """scaled dot-product attention: softmax(Q·Kᵀ / √d) · V"""
    scores = Q @ K.T / np.sqrt(Q.shape[-1])          # (토큰, 토큰) 서로 얼마나 관련 있나
    if causal:
        n_q, n_k = scores.shape
        # i 번째 질문 토큰은 자기 위치까지만 본다 (마지막 n_q 개가 질문이라고 보고 위치를 맞춤)
        future = np.triu(np.ones((n_q, n_k), dtype=bool), k=n_k - n_q + 1)
        scores = np.where(future, -np.inf, scores)   # 미래 칸은 -∞ → softmax 후 0
    weights = softmax(scores)                         # 각 행 합 = 1
    return weights @ V, weights


def print_table(weights: np.ndarray, title: str) -> None:
    print(title)
    print("  " + "질문 \\ 참고".ljust(10) + "".join(f"{t:>8}" for t in TOKENS) + "     합")
    for tok, row in zip(TOKENS, weights):
        print("  " + tok.ljust(10) + "".join(f"{w:8.2f}" for w in row) + f"  {row.sum():5.2f}")


# ── 1. Q, K, V 와 어텐션 가중치 ─────────────────────────────────────────────
Q, K, V = E @ W_q, E @ W_k, E @ W_v
print("=" * 70)
print(f"입력: {' '.join(TOKENS)}  (토큰 {len(TOKENS)}개, 임베딩 {D_MODEL}차원 → Q/K/V {D_HEAD}차원)")
print("=" * 70)
print(f"Q, K, V 모양: {Q.shape}  ← (토큰 수, 헤드 차원). 행렬 곱 3번으로 끝.")
out_full, w_full = attention(Q, K, V)
print_table(w_full, "\n[1] 마스크 없음 (양방향: 모두가 모두를 본다, BERT·임베딩 모델 방식)")
print("  → 볼 것: 각 행의 합이 1.00. 행 = '이 토큰이 다른 토큰을 얼마나 참고하나' 의 비율.")
print("           값 자체는 임의 가중치라 의미 없다. 학습이 끝난 모델에선 '취소' 가 '주문' 을 많이 보는 식이 된다.\n")

out_causal, w_causal = attention(Q, K, V, causal=True)
print_table(w_causal, "[2] causal mask (GPT·LLM 방식: 앞만 본다)")
print("  → 볼 것: 대각선 위(미래)가 전부 0.00. 첫 토큰 '환불' 은 자기 자신만 본다(1.00).")
print("           LLM 은 '다음 토큰 맞히기' 를 하므로 답을 미리 보면 안 된다 → 위 삼각형을 가린다.\n")
print(f"출력 모양: {out_causal.shape}  ← 토큰마다 '주변을 섞은' 새 벡터. 이걸 수십 층 쌓은 게 Transformer.\n")

# ── 2. KV 캐시: 토큰을 하나씩 생성할 때 ────────────────────────────────────
print("=" * 70)
print("KV 캐시: 토큰을 하나씩 생성할 때 앞 토큰의 K, V 를 다시 계산해야 하나?")
print("=" * 70)
n_gen = 200                                       # 생성할 토큰 수
seq = rng.normal(0, 1, (n_gen, D_MODEL))          # 생성되는 토큰들의 임베딩 (가상)

# (a) 캐시 없음: 매 스텝마다 지금까지의 모든 토큰에 대해 K, V 를 다시 계산
proj_no_cache = 0
last_no_cache = []
for t in range(1, n_gen + 1):
    x = seq[:t]
    K_t, V_t = x @ W_k, x @ W_v                   # t 개 토큰 전부 다시 투영
    proj_no_cache += t
    q = seq[t - 1:t] @ W_q                         # 새 토큰의 질문만 필요
    o, _ = attention(q, K_t, V_t, causal=True)
    last_no_cache.append(o[0])

# (b) 캐시 있음: 새 토큰의 K, V 만 계산해서 뒤에 붙인다
K_cache = np.empty((0, D_HEAD))
V_cache = np.empty((0, D_HEAD))
proj_cache = 0
last_cache = []
for t in range(1, n_gen + 1):
    x_new = seq[t - 1:t]
    K_cache = np.vstack([K_cache, x_new @ W_k])   # 1 개만 투영해서 추가
    V_cache = np.vstack([V_cache, x_new @ W_v])
    proj_cache += 1
    o, _ = attention(x_new @ W_q, K_cache, V_cache, causal=True)
    last_cache.append(o[0])

same = np.allclose(last_no_cache, last_cache)
flops_per_proj = 2 * 2 * D_MODEL * D_HEAD         # K, V 두 개 × (곱+더하기) × 행렬 크기
print(f"생성 토큰 {n_gen}개")
print(f"  캐시 없음: K/V 투영 {proj_no_cache:>6,}회 (= 1+2+…+{n_gen}, 토큰 수의 제곱에 비례)  "
      f"≈ {proj_no_cache * flops_per_proj:,} 연산")
print(f"  캐시 있음: K/V 투영 {proj_cache:>6,}회 (토큰당 1번)                    "
      f"≈ {proj_cache * flops_per_proj:,} 연산")
print(f"  결과 같은가? {same}   계산 절감 {proj_no_cache / proj_cache:.1f}배")
print("  → 볼 것: 결과는 똑같고 계산은 훨씬 적다. 그래서 모든 LLM 서빙 서버(Ollama, vLLM)가 KV 캐시를 쓴다.\n")

bytes_fp16 = 2
kv_bytes = 2 * K_cache.shape[0] * D_HEAD * bytes_fp16   # K 와 V 두 개
print(f"대신 메모리를 먹는다: 이 작은 예(1층, 1헤드, 헤드 {D_HEAD}차원)에서 {n_gen}토큰 = {kv_bytes:,} 바이트 (FP16)")
print("  공식: 2(K,V) × 토큰 수 × 헤드 차원 × 바이트  ← 여기에 '× 레이어 수 × KV 헤드 수' 를 곱하면 실제 모델")
per_token_8b = 2 * 32 * 8 * 128 * bytes_fp16
print(f"  8B급 모델(32층, KV 헤드 8, 헤드 128): 토큰 1개당 {per_token_8b / 1024:.0f} KiB → "
      f"8k 토큰 대화 1개 = {per_token_8b * 8192 / 2**30:.1f} GiB")
print("  → 볼 것: 컨텍스트가 길고 동시 요청이 많을수록 KV 캐시가 GPU 메모리를 잡아먹는다 → 04 장에서 계산.")

# ── 3. 그림: 어텐션 가중치 히트맵 ───────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
fig.subplots_adjust(wspace=0.35)
for ax, w, title in [(axes[0], w_full, "마스크 없음 (양방향)"), (axes[1], w_causal, "causal mask (앞만 봄)")]:
    im = ax.imshow(w, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(TOKENS)), TOKENS)
    ax.set_yticks(range(len(TOKENS)), TOKENS)
    ax.set_xlabel("참고하는 토큰 (Key)")
    ax.set_title(title)
    for i in range(len(TOKENS)):
        for j in range(len(TOKENS)):
            ax.text(j, i, f"{w[i, j]:.2f}", ha="center", va="center",
                    color="white" if w[i, j] > 0.55 else "#191919", fontsize=9)
axes[0].set_ylabel("질문하는 토큰 (Query)")
fig.colorbar(im, ax=axes, shrink=0.8, label="어텐션 가중치 (행 합 = 1)")
path = OUT / "03_attention.png"
fig.savefig(path, dpi=120, bbox_inches="tight")
print(f"\n그림 저장: {path.relative_to(HERE.parent.parent)}")
