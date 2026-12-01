"""
03-02. numpy 로 2층 신경망(MLP) 직접 만들기 — 순전파, 역전파, 업데이트

배우는 것
- 신경망 한 층 = 행렬 곱(가중치) + 더하기(편향) + 비선형 함수(활성화). 이게 전부다.
- 선형 모델(로지스틱 회귀)은 "직선 하나" 로만 나눌 수 있다 → 가운데가 정상, 바깥이 이상인 데이터는 못 나눈다.
- 은닉층(hidden layer) 하나만 넣어도 굽은 경계를 만들 수 있다 → 같은 데이터에서 성공.
- 역전파(backpropagation) = 출력의 오차를 뒤에서부터 각 가중치에 "책임만큼" 나눠 주는 계산.
- 파라미터 수 = 가중치 숫자의 개수. LLM 의 "7B" 도 같은 말이다 (04 장).

데이터
- 1부: 가상 2D 데이터 — x1 = 입력 길이(정규화), x2 = 동시 요청 수(정규화).
        평소 범위(가운데 원) = 정상, 어느 방향으로든 멀리 벗어나면 = 위험. (직선 하나로는 못 나눈다)
- 2부: sample_data.make_metrics() 의 (gpu_util, latency_p95_ms) → is_anomaly 이진 분류

준비: conda activate ai-basic
실행: python 90-extra/03-deep-learning/02_numpy_mlp.py
결과 그림: 90-extra/03-deep-learning/out/02_mlp_boundary.png
"""

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))  # 90-extra/sample_data.py import 용

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from sample_data import make_metrics  # noqa: E402

if any(f.name == "AppleGothic" for f in font_manager.fontManager.ttflist):
    plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def bce(p: np.ndarray, y: np.ndarray) -> float:
    """이진 교차 엔트로피: 정답 확률을 낮게 줄수록 크게 벌점."""
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


class MLP:
    """입력 → (은닉층 hidden 개, tanh) → 출력 1개(sigmoid). hidden=0 이면 은닉층 없는 로지스틱 회귀.

    Java 비유: 필드 = 가중치 행렬(W1, b1, W2, b2), forward() = 요청 처리, backward() = 오차 책임 나누기.
    """

    def __init__(self, n_in: int, hidden: int, seed: int = 0):
        rng = np.random.default_rng(seed)
        self.hidden = hidden
        if hidden:
            self.W1 = rng.normal(0, 1 / np.sqrt(n_in), (n_in, hidden))
            self.b1 = np.zeros(hidden)
            self.W2 = rng.normal(0, 1 / np.sqrt(hidden), (hidden, 1))
        else:
            self.W2 = rng.normal(0, 0.1, (n_in, 1))
        self.b2 = np.zeros(1)

    def n_params(self) -> int:
        params = [self.W2, self.b2] + ([self.W1, self.b1] if self.hidden else [])
        return sum(p.size for p in params)

    def forward(self, X: np.ndarray) -> np.ndarray:
        # 순전파: 행렬 곱 → 비선형 → 행렬 곱 → 확률
        if self.hidden:
            self.X = X
            self.H = np.tanh(X @ self.W1 + self.b1)   # 은닉층: (N, hidden)
            last = self.H
        else:
            self.X = last = X
        self.P = sigmoid(last @ self.W2 + self.b2).ravel()  # (N,) 이상일 확률
        return self.P

    def backward_and_update(self, y: np.ndarray, lr: float, pos_weight: float = 1.0) -> None:
        # 역전파: 출력 오차 → 마지막 층 가중치 → (tanh 를 거꾸로) → 첫 층 가중치
        N = len(y)
        w = np.where(y == 1, pos_weight, 1.0)               # 드문 클래스(이상)에 가중치
        dZ2 = ((self.P - y) * w / N)[:, None]               # sigmoid+BCE 의 기울기는 (예측 - 정답)
        last = self.H if self.hidden else self.X
        dW2 = last.T @ dZ2                                  # 책임 = 입력값 × 받은 오차
        db2 = dZ2.sum(axis=0)
        if self.hidden:
            dH = dZ2 @ self.W2.T                            # 오차를 앞 층으로 돌려보냄
            dZ1 = dH * (1 - self.H ** 2)                    # tanh 미분: 1 - tanh²
            dW1 = self.X.T @ dZ1
            db1 = dZ1.sum(axis=0)
            self.W1 -= lr * dW1
            self.b1 -= lr * db1
        self.W2 -= lr * dW2
        self.b2 -= lr * db2


def fit(model: MLP, X, y, epochs: int, lr: float, pos_weight: float = 1.0, log_every: int = 0) -> MLP:
    for epoch in range(1, epochs + 1):
        p = model.forward(X)
        model.backward_and_update(y, lr, pos_weight)
        if log_every and (epoch == 1 or epoch % log_every == 0):
            print(f"  에폭 {epoch:5d}  손실 {bce(p, y):.4f}  정확도 {np.mean((p > 0.5) == y):.3f}")
    return model


# ── 1부. 직선으로 안 나뉘는 데이터 ─────────────────────────────────────────
rng = np.random.default_rng(42)
n = 600
radius = np.concatenate([rng.normal(0.7, 0.25, n // 2), rng.normal(2.0, 0.3, n // 2)]).clip(0)
angle = rng.uniform(0, 2 * np.pi, n)
X = np.c_[radius * np.cos(angle), radius * np.sin(angle)]
y = np.r_[np.zeros(n // 2), np.ones(n // 2)]       # 0 = 정상(가운데), 1 = 위험(바깥)
idx = rng.permutation(n)
X, y = X[idx], y[idx]
X_tr, y_tr, X_te, y_te = X[:450], y[:450], X[450:], y[450:]

print("=" * 66)
print("1부. 가운데 = 정상, 바깥 = 위험 (직선 하나로는 못 나누는 데이터)")
print("=" * 66)
logreg = fit(MLP(2, hidden=0), X_tr, y_tr, epochs=2000, lr=0.5)
print("[로지스틱 회귀 (은닉층 없음 = 직선 경계)]")
print(f"  테스트 정확도 {np.mean((logreg.forward(X_te) > 0.5) == y_te):.3f}   파라미터 {logreg.n_params()}개")
print("  → 볼 것: 약 0.5 근처 = 동전 던지기 수준. 직선 하나로는 원을 못 그린다.\n")

print("[MLP (은닉층 16개, tanh) 학습 과정]")
mlp = fit(MLP(2, hidden=16), X_tr, y_tr, epochs=2000, lr=0.5, log_every=500)
print(f"  테스트 정확도 {np.mean((mlp.forward(X_te) > 0.5) == y_te):.3f}   파라미터 {mlp.n_params()}개 "
      f"(W1 2×16 + b1 16 + W2 16×1 + b2 1)")
print("  → 볼 것: 손실이 에폭마다 줄고, 은닉층 하나로 정확도가 크게 오른다. 비선형 함수(tanh) 덕분에 굽은 경계가 가능.\n")

# 결정 경계 그림
fig, axes = plt.subplots(1, 2, figsize=(11, 5))
gx, gy = np.meshgrid(np.linspace(-3, 3, 200), np.linspace(-3, 3, 200))
grid = np.c_[gx.ravel(), gy.ravel()]
for ax, model, title in [(axes[0], logreg, "로지스틱 회귀 (직선) — 실패"), (axes[1], mlp, "MLP 은닉층 16 — 성공")]:
    prob = model.forward(grid).reshape(gx.shape)
    ax.contourf(gx, gy, prob, levels=[0, 0.5, 1], colors=["#cce3fd", "#fde0d2"], alpha=0.8)
    ax.contour(gx, gy, prob, levels=[0.5], colors="#191919", linewidths=1.5)
    ax.scatter(*X_te[y_te == 0].T, s=12, color="#257de0", label="정상 (가운데)")
    ax.scatter(*X_te[y_te == 1].T, s=12, color="#f47230", label="위험 (바깥)")
    ax.set_title(title)
    ax.set_xlabel("x1 입력 길이 (정규화)")
    ax.set_ylabel("x2 동시 요청 수 (정규화)")
    ax.legend(frameon=False, loc="upper right")
    ax.set_aspect("equal")
fig.tight_layout()
path = OUT / "02_mlp_boundary.png"
fig.savefig(path, dpi=120)
print(f"그림 저장: {path.relative_to(HERE.parent.parent)}  (검은 선 = 결정 경계)\n")

# ── 2부. 실제(가상) 운영 지표에 적용 ───────────────────────────────────────
print("=" * 66)
print("2부. GPU 사용률 + p95 지연 → 이상(is_anomaly) 분류")
print("=" * 66)
m = make_metrics()
feats = m[["gpu_util", "latency_p95_ms"]].to_numpy(dtype=float)
labels = m["is_anomaly"].to_numpy(dtype=float)
kinds = m["anomaly_kind"].to_numpy()
# 시간 순서로 앞 70% 학습, 뒤 30% 테스트 → 테스트에 drift, night 가 들어간다
cut = int(len(m) * 0.7)
mu, sd = feats[:cut].mean(axis=0), feats[:cut].std(axis=0)
Xm = (feats - mu) / sd                               # 정규화는 학습 구간 통계로만
Xm_tr, ym_tr = Xm[:cut], labels[:cut]
Xm_te, ym_te, k_te = Xm[cut:], labels[cut:], kinds[cut:]
pos_weight = (ym_tr == 0).sum() / max((ym_tr == 1).sum(), 1)   # 이상이 드물어서 가중치로 균형
print(f"학습 {len(ym_tr):,}행 (이상 {int(ym_tr.sum())}) / 테스트 {len(ym_te):,}행 (이상 {int(ym_te.sum())})")

for name, model in [("로지스틱 회귀", MLP(2, 0)), ("MLP 은닉 16", MLP(2, 16))]:
    fit(model, Xm_tr, ym_tr, epochs=1500, lr=0.3, pos_weight=pos_weight)
    pred = model.forward(Xm_te) > 0.5
    tp = np.sum(pred & (ym_te == 1))
    precision = tp / max(pred.sum(), 1)
    recall = tp / max((ym_te == 1).sum(), 1)
    by_kind = {k: f"{np.mean(pred[k_te == k]):.2f}" for k in ["drift", "night"] if (k_te == k).any()}
    print(f"  {name:<12} 정밀도 {precision:.2f}  재현율 {recall:.2f}  종류별 탐지율 {by_kind}")
print("  → 볼 것: 여기선 은닉층을 넣어도 나아지지 않는다. 학습 구간의 이상은 spike·stuck 30개뿐이라 배울 게 적고,")
print("           drift(지연만 서서히 오름)는 'GPU 대비 지연이 높다' 가 커진 뒤에야 잡히며,")
print("           night(새벽인데 낮처럼 바쁨)는 두 숫자만 보면 평범한 낮과 똑같아 하나도 못 잡는다.")
print("  → 교훈: 모델을 키우는 것보다 '시각' 같은 특성을 넣는 게 먼저다 → 05 장 이상 탐지에서 계절성으로 푼다.")
