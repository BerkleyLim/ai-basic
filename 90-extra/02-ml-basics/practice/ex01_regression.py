"""
실습 01: 사용자 수 → 하루 요청 수 회귀 모델 만들고 RMSE 재기

할 일: TODO 를 채워서 학습 → 예측 → RMSE/R² 출력까지 완성한다.
막히면: ../01_regression.py 참고 (정답 코드)
실행: python 90-extra/02-ml-basics/practice/ex01_regression.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

sys.path.append(str(Path(__file__).resolve().parents[2]))  # 90-extra/sample_data.py
from sample_data import make_usage_growth  # noqa: E402

df = make_usage_growth()
split = int(len(df) * 0.8)                      # 시간 순서대로: 앞 80% 학습, 뒤 20% 검증
features = ["active_users", "is_weekend"]
X_train, y_train = df[features].iloc[:split], df["requests"].iloc[:split]
X_test, y_test = df[features].iloc[split:], df["requests"].iloc[split:]

# TODO 1: LinearRegression 을 만들고 학습 데이터로 fit 하기
model = None

if model is None:
    print("TODO 1 을 채우세요. (정답: 90-extra/02-ml-basics/01_regression.py 의 2번)")
    sys.exit(0)

pred = model.predict(X_test)

# TODO 2: RMSE 계산 = sqrt( 평균( (정답 - 예측)² ) )
#   힌트: np.sqrt(np.mean((y_test - pred) ** 2))
rmse = None

if rmse is None:
    print("TODO 2 를 채우세요.")
    sys.exit(0)

print(f"계수: 사용자 1명당 {model.coef_[0]:.2f}건, 주말 {model.coef_[1]:+.0f}건, 절편 {model.intercept_:.0f}")
print(f"RMSE = {rmse:,.0f}건, R² = {r2_score(y_test, pred):.3f}")

# TODO 3: 사용자 3,000명 평일(is_weekend=0)의 하루 요청 수를 예측하고,
#         요청당 GPU 0.8초라면 하루 GPU 처리 시간이 몇 시간인지 출력
#   힌트: model.predict(pd.DataFrame([[3000, 0]], columns=features))[0] * 0.8 / 3600
#   (기본 모델이면 약 11시간. 01_regression.py 는 3-2 에서 상호작용 특징을 더해 12.1시간이 나온다)
gpu_hours = None

if gpu_hours is None:
    print("TODO 3 을 채우세요.")
else:
    print(f"사용자 3,000명 평일: GPU 처리 {gpu_hours:.1f}시간/일")

# 도전: 특징에 active_users * is_weekend (상호작용) 열을 추가하면 RMSE 가 줄어드는가?
#       (sample_data 는 '주말엔 1인당 요청이 35% 적다' 로 만들었다 → 주말 효과가 사용자 수에 비례)
_ = (np, pd)  # TODO 3 · 도전 과제에서 쓸 도구들
