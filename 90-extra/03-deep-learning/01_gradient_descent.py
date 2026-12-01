"""
03-01. 경사하강법(Gradient Descent)으로 직선 y = a·x + b 를 직접 학습하기

배우는 것
- "학습" = 손실(틀린 정도)이 줄어드는 방향으로 가중치(a, b)를 조금씩 고치는 반복. 이것뿐이다.
- 기울기(gradient) = "a 를 살짝 키우면 손실이 얼마나 늘어나나". 반대 방향으로 가면 손실이 준다.
- 학습률(learning rate) = 한 번에 얼마나 고칠지. 너무 작으면 느리고, 너무 크면 발산(폭주)한다.
- 02 장의 회귀(공식으로 한 번에 푸는 최소제곱)와 **같은 답**이 나온다. 신경망은 공식이 없어서 이 방법만 쓴다.

데이터: sample_data.make_usage_growth() — 활성 사용자 수(x) → 하루 LLM 요청 수(y)

준비: conda activate ai-basic
실행: python 90-extra/03-deep-learning/01_gradient_descent.py
결과 그림: 90-extra/03-deep-learning/out/01_gradient_descent.png
"""

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))  # 90-extra/sample_data.py import 용

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # 화면에 띄우지 않고 파일로만 저장
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from sample_data import make_usage_growth  # noqa: E402

if any(f.name == "AppleGothic" for f in font_manager.fontManager.ttflist):
    plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

# ── 1. 데이터 준비 ──────────────────────────────────────────────────────────
df = make_usage_growth()
x_raw = df["active_users"].to_numpy(dtype=float)
y_raw = df["requests"].to_numpy(dtype=float)

# 정규화(평균 0, 표준편차 1): 단위가 큰 숫자(요청 수천 건)를 그대로 쓰면 기울기가 너무 커서 학습률 잡기가 어렵다.
# Java 비유: 서로 다른 단위(ms, 초)를 비교하기 전에 같은 단위로 맞추는 것.
x_mean, x_std = x_raw.mean(), x_raw.std()
y_mean, y_std = y_raw.mean(), y_raw.std()
x = (x_raw - x_mean) / x_std
y = (y_raw - y_mean) / y_std
n = len(x)


def train(lr: float, epochs: int = 60) -> tuple[float, float, list[float]]:
    """경사하강법. 매 에폭마다 전체 데이터로 손실과 기울기를 계산하고 a, b 를 고친다."""
    a, b = 0.0, 0.0  # 가중치 초기값 (아무것도 모르는 상태)
    history = []
    for _ in range(epochs):
        y_pred = a * x + b                       # 순전파: 지금 가중치로 예측
        error = y_pred - y
        loss = np.mean(error ** 2)               # 손실: 평균 제곱 오차(MSE)
        history.append(float(loss))
        if not np.isfinite(loss) or loss > 1e6:  # 발산하면 중단
            break
        grad_a = 2 * np.mean(error * x)          # ∂loss/∂a
        grad_b = 2 * np.mean(error)              # ∂loss/∂b
        a -= lr * grad_a                         # 기울기 반대 방향으로 한 걸음
        b -= lr * grad_b
    return a, b, history


def to_original(a: float, b: float) -> tuple[float, float]:
    """정규화된 공간의 (a, b) 를 원래 단위 (요청 수 = 기울기 × 사용자 수 + 절편) 로 되돌린다."""
    slope = a * y_std / x_std
    intercept = y_mean + b * y_std - slope * x_mean
    return slope, intercept


# ── 2. 학습률 3가지 비교 ────────────────────────────────────────────────────
print("=" * 64)
print("학습률(lr) 비교 — 같은 데이터, 같은 60 에폭")
print("=" * 64)
runs = {"너무 작음 lr=0.005": 0.005, "적당 lr=0.1": 0.1, "너무 큼 lr=1.05": 1.05}
results = {}
for name, lr in runs.items():
    a, b, hist = train(lr)
    results[name] = (a, b, hist)
    last = hist[-1]
    shown = f"{last:,.4f}" if last < 1e6 else "발산 (∞)"
    print(f"{name:<18} 첫 손실 {hist[0]:.4f} → 마지막 손실 {shown:<12} (에폭 {len(hist)})")
print("→ 볼 것: 너무 작으면 60번 돌아도 손실이 아직 크고, 너무 크면 손실이 오히려 커진다(발산).")
print("        운영 비유: 학습률은 application.yml 의 설정값(하이퍼파라미터). 잘못 잡으면 학습 자체가 실패한다.\n")

# ── 3. 공식(최소제곱) 답과 비교 = 02 장 회귀와 같은 답 ─────────────────────
a, b, hist = results["적당 lr=0.1"]
gd_slope, gd_intercept = to_original(a, b)
ls_slope, ls_intercept = np.polyfit(x_raw, y_raw, deg=1)  # 공식으로 한 번에 (02 장 LinearRegression 과 같은 계산)
print("=" * 64)
print("경사하강법 답 vs 공식(최소제곱) 답")
print("=" * 64)
print(f"경사하강법 : 요청 수 = {gd_slope:7.3f} × 사용자 수 + {gd_intercept:8.1f}")
print(f"최소제곱   : 요청 수 = {ls_slope:7.3f} × 사용자 수 + {ls_intercept:8.1f}")
print("→ 볼 것: 거의 같다. 직선은 공식이 있어 한 번에 풀지만, 신경망은 공식이 없어 경사하강법으로만 푼다.")
print(f"→ 해석: 사용자 1명이 늘면 하루 요청이 약 {gd_slope:.1f}건 는다 (주말이 섞여 데이터 생성값 18보다 조금 낮다).\n")

# ── 4. 그림 ─────────────────────────────────────────────────────────────────
COLORS = ["#257de0", "#f47230", "#00b894"]  # 고정 순서 범주 색 (blue, orange, aqua)
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
ax = axes[0]
for color, (name, (_, _, h)) in zip(COLORS, results.items()):
    h = np.clip(h, None, 10)  # 발산 곡선이 그림을 덮지 않게 위를 자른다
    ax.plot(range(1, len(h) + 1), h, color=color, linewidth=2, label=name)
ax.set_yscale("log")
ax.set_xlabel("에폭 (전체 데이터를 한 번 다 본 횟수)")
ax.set_ylabel("손실 MSE (로그 축, 정규화 단위)")
ax.set_title("학습률에 따른 손실 곡선 (발산 곡선은 10 에서 잘라 표시)")
ax.legend(frameon=False)
ax.grid(alpha=0.25)

ax = axes[1]
ax.scatter(x_raw, y_raw, s=10, color="#9c9c9c", label="일별 데이터")
xs = np.linspace(x_raw.min(), x_raw.max(), 50)
ax.plot(xs, gd_slope * xs + gd_intercept, color=COLORS[0], linewidth=2, label="경사하강법 직선")
ax.plot(xs, ls_slope * xs + ls_intercept, color=COLORS[1], linewidth=2, linestyle="--", label="공식(최소제곱) 직선")
ax.set_xlabel("활성 사용자 수")
ax.set_ylabel("하루 LLM 요청 수")
ax.set_title("두 방법의 직선이 겹친다")
ax.legend(frameon=False)
ax.grid(alpha=0.25)
fig.tight_layout()
path = OUT / "01_gradient_descent.png"
fig.savefig(path, dpi=120)
print(f"그림 저장: {path.relative_to(HERE.parent.parent)}")
