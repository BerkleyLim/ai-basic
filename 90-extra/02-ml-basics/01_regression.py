"""
01. 회귀: 사용자 수로 하루 요청 수 예측 → GPU 용량 계획

배우는 것
- 선형회귀 = y ≈ w0 + w1*x1 + w2*x2. "가중치(w) 찾기" 가 곧 학습이다.
- 최소제곱법을 numpy 로 직접 한 번(정규방정식), sklearn LinearRegression 으로 한 번 → 같은 답
- 시간 순서 데이터는 "과거로 학습, 최근으로 검증" 으로 나눈다
- 지표: MAE, RMSE, R²
- 특징 하나(사용자 수 × 주말)를 더하면 같은 모델이 크게 좋아진다 (특징 공학)
- 모델로 용량 계획: 사용자 3,000명이면 하루 요청 몇 건, GPU 처리 시간 몇 시간?

준비: conda activate ai-basic
실행: python 90-extra/02-ml-basics/01_regression.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from sample_data import make_usage_growth  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


# ── 0. 데이터 ───────────────────────────────────────────────────────────────
df = make_usage_growth()
title("0. 데이터: 서비스 오픈 후 120일")
print(df.head(3).to_string(index=False))
print("...")
print(df.tail(3).to_string(index=False))
print("→ 입력(특징, X) = active_users, is_weekend / 정답(타깃, y) = requests")

# 시간 순서대로 분리: 앞 96일로 학습, 마지막 24일로 검증 (미래를 맞히는지 본다)
# 무작위로 섞으면 "미래 데이터로 과거를 맞히는" 반칙이 된다.
split = int(len(df) * 0.8)
train, test = df.iloc[:split], df.iloc[split:]
X_train = train[["active_users", "is_weekend"]].to_numpy(dtype=float)
y_train = train["requests"].to_numpy(dtype=float)
X_test = test[["active_users", "is_weekend"]].to_numpy(dtype=float)
y_test = test["requests"].to_numpy(dtype=float)
print(f"학습 {len(train)}일 / 검증 {len(test)}일 (마지막 {len(test)}일은 학습에 안 씀)")

# ── 1. numpy 로 직접: 정규방정식 ─────────────────────────────────────────────
title("1. 최소제곱법 직접 구현 (정규방정식)")
# 오차 제곱합 Σ(y - Xw)² 을 최소로 만드는 w 는 공식으로 바로 나온다: (XᵀX) w = Xᵀy
Xb = np.column_stack([np.ones(len(X_train)), X_train])  # 맨 앞에 1 열 → 절편 w0
w = np.linalg.solve(Xb.T @ Xb, Xb.T @ y_train)
print(f"w0(절편)={w[0]:.1f}, w1(사용자 1명당)={w[1]:.2f}, w2(주말이면)={w[2]:.1f}")
print("→ '사용자 1명 늘면 하루 요청 약 w1 건 증가, 주말이면 w2 건 변화' 로 읽는다. 이게 선형회귀의 장점(설명 가능)")

# ── 2. sklearn 으로: 같은 답인지 확인 ────────────────────────────────────────
title("2. sklearn LinearRegression")
model = LinearRegression().fit(X_train, y_train)   # fit = 학습 (Spring 으로 치면 빌드)
print(f"w0={model.intercept_:.1f}, w1={model.coef_[0]:.2f}, w2={model.coef_[1]:.1f}")
print("직접 구현과 같은가:", np.allclose(w, [model.intercept_, *model.coef_]),
      " → sklearn 도 안에서 같은 최소제곱을 푼다. 라이브러리는 마법이 아니다")

# ── 3. 평가 ─────────────────────────────────────────────────────────────────
title("3. 검증 데이터로 평가")
pred = model.predict(X_test)                        # predict = 추론 (런타임 요청 처리)
mae = mean_absolute_error(y_test, pred)
rmse = mean_squared_error(y_test, pred) ** 0.5
r2 = r2_score(y_test, pred)
print(f"MAE  = {mae:,.0f}건   → 평균적으로 하루 요청 수를 이만큼 틀린다")
print(f"RMSE = {rmse:,.0f}건   → MAE 와 비슷하지만 크게 틀린 날에 벌점을 더 준다 (MAE 보다 크면 '가끔 크게 틀림')")
print(f"R²   = {r2:.3f}     → 1 이면 완벽, 0 이면 '그냥 평균으로 찍기' 수준. 0.9 이상이면 용량 계획에 쓸 만")
print(f"참고: 검증 기간 평균 요청 수 {y_test.mean():,.0f}건 대비 오차율 약 {mae / y_test.mean() * 100:.1f}%")

# R² 가 기대보다 낮은 이유: "주말이면 -2,400건" 처럼 고정값을 빼는 모델인데,
# 실제로는 "주말엔 1인당 요청이 줄어든다" → 사용자가 많을수록 주말 감소폭도 커진다.
# 특징을 하나 더 만든다: users × weekend (상호작용 특징). 모델을 바꾸는 게 아니라 입력을 고치는 것 = 특징 공학
title("3-2. 특징 하나 추가: 사용자 수 × 주말 (상호작용)")


def with_interaction(X):
    return np.column_stack([X, X[:, 0] * X[:, 1]])


model2 = LinearRegression().fit(with_interaction(X_train), y_train)
pred2 = model2.predict(with_interaction(X_test))
rmse2 = mean_squared_error(y_test, pred2) ** 0.5
r2_2 = r2_score(y_test, pred2)
print(f"계수: 사용자 1명당 평일 {model2.coef_[0]:.2f}건, 주말엔 1명당 {model2.coef_[2]:+.2f}건 추가 변화")
print(f"RMSE {rmse:,.0f} → {rmse2:,.0f}건,  R² {r2:.3f} → {r2_2:.3f}")
print("→ 같은 선형회귀인데 입력 하나로 크게 좋아졌다. 표 데이터 ML 의 실력은 모델보다 '좋은 특징' 에서 나올 때가 많다")
print("  (가상 데이터는 '주말엔 1인당 35% 감소' 로 만들었다 → 18 × 0.35 ≈ 6.3건. 계수가 비슷하게 나왔는지 보자)")
model, r2 = model2, r2_2   # 아래 용량 계획과 그림은 개선된 모델로

# ── 4. 용량 계획 ────────────────────────────────────────────────────────────
title("4. 용량 계획: 사용자 3,000명이 되면?")
GPU_SEC_PER_REQ = 0.8   # 가정: 요청 1건당 평균 GPU 점유 0.8초 (실측은 vLLM 지표로)
BUSY_SHARE = 0.8        # 가정: 하루 요청의 80% 가 업무시간 9시간에 몰림 (01 장 로그 분석에서 확인한 패턴)
for users, weekend in [(3000, 0), (3000, 1), (6000, 0)]:
    req = model.predict(with_interaction(np.array([[users, weekend]], dtype=float)))[0]
    gpu_hours = req * GPU_SEC_PER_REQ / 3600
    busy_gpu = req * BUSY_SHARE * GPU_SEC_PER_REQ / (9 * 3600)   # 업무시간 동안 평균적으로 바쁜 GPU 수
    print(f"사용자 {users:,}명 {'주말' if weekend else '평일'}: 요청 {req:,.0f}건/일 "
          f"→ GPU 처리 {gpu_hours:,.1f}시간/일 → 업무시간 평균 GPU {busy_gpu:.2f}장 분량")
print("→ '평균 GPU 장수' 는 하한선. 피크(분 단위 몰림)·배치 효율·여유분(보통 x1.5~2)을 더해 실제 장수를 정한다")
print("→ 학습 범위(최대 사용자 약 900명) 밖으로 3~6배 늘려 예측하는 건 '외삽' 이라 위험. 사용자가 늘면 다시 학습한다")

# ── 5. 그림 ─────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for wk, color, name in [(0, "#2c7fb8", "평일"), (1, "#f39c12", "주말")]:
    m = df["is_weekend"] == wk
    ax.scatter(df.loc[m, "active_users"], df.loc[m, "requests"], s=14, color=color, label=f"실제 ({name})")
    xs = np.linspace(df["active_users"].min(), df["active_users"].max(), 50)
    ax.plot(xs, model.predict(with_interaction(np.column_stack([xs, np.full_like(xs, wk)]))), color=color, linewidth=2,
            label=f"회귀선 ({name})")
ax.set_xlabel("활성 사용자 수")
ax.set_ylabel("하루 요청 수")
ax.set_title(f"사용자 수 → 요청 수 선형회귀 (검증 R²={r2:.3f})")
ax.legend()
fig.tight_layout()
path = OUT / "regression_users_requests.png"
fig.savefig(path, dpi=120)
print(f"\n그림 저장: {path.relative_to(HERE.parent.parent)}  → 점이 선 주위에 고르게 퍼져 있으면 선형 가정이 맞다")
