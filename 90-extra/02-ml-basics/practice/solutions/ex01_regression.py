"""
실습 01: 사용자 수 → 하루 요청 수 회귀 모델 만들고 RMSE 재기 + 상호작용 특징으로 개선
정답본. 먼저 ../ex01_regression.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/02-ml-basics/practice/solutions/ex01_regression.py)

할 일: TODO 를 채워서 학습 → 예측 → RMSE/R² → 특징 추가 → GPU 시간 계산까지 완성한다.
막히면: 90-extra/02-ml-basics/01_regression.py 참고 (2~4번)
정답: 90-extra/02-ml-basics/practice/solutions/ex01_regression.py
실행: python 90-extra/02-ml-basics/practice/ex01_regression.py

예제와 같은 설정: 데이터 make_usage_growth(), 시간순 앞 80% 학습 / 뒤 20% 검증, LinearRegression,
  3-2 의 상호작용 특징(사용자 수 × 주말), 사용자 3,000명 평일 · 요청당 GPU 0.8초.
  → TODO 를 다 채우면 01_regression.py 의 3번·3-2번·4번 첫 줄과 같은 숫자가 나온다.

기대 결과 (정답본 실행 값)
  - 기본 모델(특징 2개)     : RMSE 1,271건, R² 0.725   (예제 3번과 같음)
  - + 상호작용 특징(3개)    : RMSE   252건, R² 0.989   계수 평일 18.06건/명, 주말 -6.62건/명 (예제 3-2번과 같음)
  - 사용자 3,000명 평일     : 요청 54,441건/일 → GPU 처리 12.1시간/일 (예제 4번 첫 줄과 같음)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

EXTRA = next(p for p in Path(__file__).resolve().parents if p.name == "90-extra")
sys.path.append(str(EXTRA))  # 90-extra/sample_data.py
from sample_data import make_usage_growth  # noqa: E402

GPU_SEC_PER_REQ = 0.8                           # 가정: 요청 1건당 GPU 0.8초 (01_regression.py 4번과 같음)

df = make_usage_growth()
split = int(len(df) * 0.8)                      # 시간 순서대로: 앞 80% 학습, 뒤 20% 검증
features = ["active_users", "is_weekend"]
X_train, y_train = df[features].iloc[:split], df["requests"].iloc[:split]
X_test, y_test = df[features].iloc[split:], df["requests"].iloc[split:]

# TODO 1: LinearRegression 을 만들고 학습 데이터로 fit 하기
model = LinearRegression().fit(X_train, y_train)

if model is None:
    print("TODO 1 을 채우세요. (정답본: 90-extra/02-ml-basics/practice/solutions/ex01_regression.py)")
    sys.exit(0)

pred = model.predict(X_test)

# TODO 2: RMSE 계산 = sqrt( 평균( (정답 - 예측)² ) )
#   힌트: np.sqrt(np.mean((y_test - pred) ** 2))
rmse = np.sqrt(np.mean((y_test - pred) ** 2))

if rmse is None:
    print("TODO 2 를 채우세요.")
    sys.exit(0)

print("[기본 모델] 특징: 사용자 수, 주말 여부")
print(f"  계수: 사용자 1명당 {model.coef_[0]:.2f}건, 주말 {model.coef_[1]:+.0f}건, 절편 {model.intercept_:.0f}")
print(f"  RMSE = {rmse:,.0f}건, R² = {r2_score(y_test, pred):.3f}")


def with_interaction(X: pd.DataFrame) -> pd.DataFrame:
    """특징에 '사용자 수 × 주말' 열을 하나 더 붙인다 (01_regression.py 3-2 의 with_interaction 과 같은 계산)."""
    # TODO 3: X 에 users_x_weekend = active_users * is_weekend 열을 추가해 반환
    #   힌트: X.assign(users_x_weekend=X["active_users"] * X["is_weekend"])
    #   왜? sample_data 는 '주말엔 1인당 요청이 35% 적다' 로 만들었다 → 주말 감소폭이 사용자 수에 비례
    return X.assign(users_x_weekend=X["active_users"] * X["is_weekend"])


if with_interaction(X_train) is None:
    print("TODO 3 을 채우세요. (상호작용 특징)")
    sys.exit(0)

model2 = LinearRegression().fit(with_interaction(X_train), y_train)
pred2 = model2.predict(with_interaction(X_test))
rmse2 = np.sqrt(np.mean((y_test - pred2) ** 2))
print("\n[+ 상호작용 특징] 사용자 수 × 주말")
print(f"  계수: 사용자 1명당 평일 {model2.coef_[0]:.2f}건, 주말엔 1명당 {model2.coef_[2]:+.2f}건 추가 변화")
print(f"  RMSE {rmse:,.0f} → {rmse2:,.0f}건,  R² {r2_score(y_test, pred):.3f} → {r2_score(y_test, pred2):.3f}")

# TODO 4: 개선된 model2 로 사용자 3,000명 평일(is_weekend=0)의 하루 요청 수를 예측하고,
#         요청당 GPU 0.8초라면 하루 GPU 처리 시간이 몇 시간인지 계산
#   힌트: req = model2.predict(with_interaction(pd.DataFrame([[3000, 0]], columns=features)))[0]
#         gpu_hours = req * GPU_SEC_PER_REQ / 3600
req = model2.predict(with_interaction(pd.DataFrame([[3000, 0]], columns=features)))[0]
gpu_hours = req * GPU_SEC_PER_REQ / 3600

if gpu_hours is None:
    print("\nTODO 4 를 채우세요.")
else:
    print(f"\n사용자 3,000명 평일: 요청 {req:,.0f}건/일 → GPU 처리 {gpu_hours:.1f}시간/일")
    print("  (기본 모델로 계산하면 약 11.1시간. 주말 효과를 잘못 잡은 모델은 용량 계획도 1시간 틀린다)")

# 도전: 주말(is_weekend=1)과 사용자 6,000명도 계산해 01_regression.py 4번 표와 맞춰 보자.
