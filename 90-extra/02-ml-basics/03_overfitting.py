"""
03. 과적합 vs 과소적합: 모델이 "외운" 건지 "배운" 건지 구별하기

배우는 것
- 결정트리 깊이(max_depth) 1~20 을 바꾸며 학습 점수 vs 검증 점수 → 과적합 곡선
- 다항 회귀 차수(1, 3, 9, 15)로 같은 현상 다시 보기
- 교차검증(cross_val_score): 검증을 한 번이 아니라 여러 번 돌려 평균 내기
- 하이퍼파라미터(max_depth, 차수) = application.yml 설정값. 학습이 아니라 사람이 고르는 값

준비: conda activate ai-basic
실행: python 90-extra/02-ml-basics/03_overfitting.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.tree import DecisionTreeRegressor

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from sample_data import make_request_log  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


# ── 0. 데이터: 요청 로그에서 지연 예측 ──────────────────────────────────────
log = make_request_log()
log = log[log["status"] == 200].sample(1500, random_state=0)   # 정상 요청 1,500건만
X = log[["prompt_tokens", "completion_tokens"]].to_numpy()
y = log["latency_ms"].to_numpy()
X_train, X_valid, y_train, y_valid = train_test_split(X, y, test_size=0.3, random_state=42)
title("0. 문제: 입력/출력 토큰 수 → 지연(ms) 예측 (결정트리)")
print(f"학습 {len(X_train)}건 / 검증 {len(X_valid)}건. 지연에는 토큰으로 설명 안 되는 잡음(대기열, GPU 상태)이 섞여 있다")

# ── 1. 결정트리 깊이별 점수 ────────────────────────────────────────────────
title("1. max_depth 별 R² (학습 vs 검증)")
depths = list(range(1, 21))
train_scores, valid_scores = [], []
for d in depths:
    tree = DecisionTreeRegressor(max_depth=d, random_state=0).fit(X_train, y_train)
    train_scores.append(tree.score(X_train, y_train))   # score = R²
    valid_scores.append(tree.score(X_valid, y_valid))

print(" depth | 학습 R² | 검증 R² | 차이")
for d in [1, 2, 3, 4, 5, 6, 8, 10, 15, 20]:
    i = d - 1
    print(f"  {d:4d} |  {train_scores[i]:.3f} |  {valid_scores[i]:.3f} | {train_scores[i] - valid_scores[i]:+.3f}")
best = depths[int(np.argmax(valid_scores))]
print(f"→ 검증 R² 최고는 depth={best}. 그보다 얕으면 과소적합(둘 다 낮음), 깊으면 과적합(학습만 1 로 가고 검증은 떨어짐)")
print("→ depth 20 의 학습 R² ≈ 1 은 '잡음까지 외웠다' 는 뜻. 시험 문제를 외운 학생 = 새 문제엔 약하다")

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(depths, train_scores, "o-", label="학습 R²")
ax.plot(depths, valid_scores, "s-", label="검증 R²")
ax.axvline(best, color="gray", linestyle="--", label=f"검증 최고 depth={best}")
ax.set_xlabel("max_depth (모델 복잡도)")
ax.set_ylabel("R²")
ax.set_title("과적합 곡선: 복잡할수록 학습 점수는 오르지만 검증 점수는 어느 순간 떨어진다")
ax.legend()
fig.tight_layout()
path = OUT / "overfitting_tree_depth.png"
fig.savefig(path, dpi=120)
print(f"그림 저장: {path.relative_to(HERE.parent.parent)}")

# ── 2. 다항 회귀 차수 ──────────────────────────────────────────────────────
title("2. 다항 회귀: 시간대 → 요청 수 (점 15개로 곡선 맞추기)")
rng = np.random.default_rng(0)
hours = np.sort(rng.uniform(0, 24, 15))
true_curve = lambda h: 10 + 50 * np.clip(np.sin((h - 6) / 24 * 2 * np.pi), 0, None)  # noqa: E731
req = true_curve(hours) + rng.normal(0, 6, len(hours))
hv = np.linspace(0.5, 23.5, 40)                     # 검증용: 다른 시각들
rv = true_curve(hv) + rng.normal(0, 6, len(hv))
x_scale = lambda h: (h - 12) / 12  # noqa: E731  -1~1 로 줄여야 높은 차수에서 숫자가 안 터진다

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.scatter(hours, req, color="black", zorder=3, label="학습 점 15개")
grid = np.linspace(0, 24, 300)
print(" 차수 | 학습 RMSE | 검증 RMSE")
for deg in [1, 3, 9, 14]:
    coef = np.polyfit(x_scale(hours), req, deg)
    tr = np.sqrt(np.mean((np.polyval(coef, x_scale(hours)) - req) ** 2))
    va = np.sqrt(np.mean((np.polyval(coef, x_scale(hv)) - rv) ** 2))
    print(f"  {deg:3d} | {tr:9.1f} | {va:9.1f}")
    ax.plot(grid, np.clip(np.polyval(coef, x_scale(grid)), -50, 150), label=f"{deg}차")
print("→ 1차(직선)는 둘 다 나쁨 = 과소적합. 14차는 학습 점 15개를 거의 다 지나가(학습 RMSE≈0) 검증이 폭발 = 과적합")
print("→ 파라미터(계수) 수가 데이터 수에 가까워지면 외우기 시작한다. LLM 파인튜닝에서 데이터가 적을 때도 같다")
ax.set_ylim(-30, 120)
ax.set_xlabel("시각")
ax.set_ylabel("요청 수")
ax.set_title("다항 회귀 차수별: 14차는 점을 다 지나지만 점 사이에서 엉뚱하게 휜다")
ax.legend()
fig.tight_layout()
path = OUT / "overfitting_polynomial.png"
fig.savefig(path, dpi=120)
print(f"그림 저장: {path.relative_to(HERE.parent.parent)}")

# ── 3. 교차검증 ────────────────────────────────────────────────────────────
title("3. 교차검증 (5-fold): 검증 점수를 한 번이 아니라 5번 재서 평균")
for d in [2, best, 20]:
    scores = cross_val_score(DecisionTreeRegressor(max_depth=d, random_state=0), X, y, cv=5, scoring="r2")
    print(f"depth={d:2d}: 5번 R² = {np.round(scores, 3)}  평균 {scores.mean():.3f} ± {scores.std():.3f}")
print("→ 데이터를 5등분해 '4개로 학습, 1개로 검증' 을 5번. 운 좋은 분리 하나에 속지 않는다")
print("→ 하이퍼파라미터는 교차검증으로 고르고, 테스트셋은 맨 마지막에 딱 한 번만 쓴다 (테스트를 보고 고르면 그것도 반칙)")
