"""실습 03-1: 경사하강법의 기울기 계산과 업데이트를 직접 채우기

할 일: TODO 3곳을 채워서 손실이 줄어들게 만든다.
막히면: ../01_gradient_descent.py 의 train() (정답 코드)
실행: python 90-extra/03-deep-learning/practice/ex01_gradient_descent.py

문제 상황: 활성 사용자 수(x)로 하루 LLM 요청 수(y)를 예측하는 직선 y = a·x + b 를 학습한다.
         정답 기울기는 공식(np.polyfit)으로 구해 두었으니, 경사하강법 결과가 여기에 가까워지면 성공.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[2]))  # 90-extra/sample_data.py import 용
from sample_data import make_usage_growth  # noqa: E402

df = make_usage_growth()
x_raw = df["active_users"].to_numpy(dtype=float)
y_raw = df["requests"].to_numpy(dtype=float)
x = (x_raw - x_raw.mean()) / x_raw.std()   # 정규화
y = (y_raw - y_raw.mean()) / y_raw.std()

LR = 0.1
a, b = 0.0, 0.0
for epoch in range(1, 61):
    y_pred = a * x + b
    error = y_pred - y
    loss = np.mean(error ** 2)

    # TODO 1: 손실(MSE)을 a 로 미분한 값. 힌트: 2 × 평균(오차 × x)
    grad_a = None
    # TODO 2: 손실(MSE)을 b 로 미분한 값. 힌트: 2 × 평균(오차)
    grad_b = None

    if grad_a is None or grad_b is None:
        print("TODO 1, 2 를 채우세요: grad_a, grad_b (기울기) 계산")
        sys.exit(0)

    # TODO 3: 기울기 반대 방향으로 학습률만큼 이동 (a 와 b 둘 다)
    pass

    if epoch % 10 == 0:
        print(f"에폭 {epoch:3d}  손실 {loss:.4f}  a={a:.4f} b={b:.4f}")

slope = a * y_raw.std() / x_raw.std()
answer, _ = np.polyfit(x_raw, y_raw, 1)
print(f"\n경사하강법 기울기 {slope:.3f}  vs  공식 기울기 {answer:.3f}")
if abs(slope - answer) < 0.5:
    print("성공! 사용자 1명당 하루 요청 수를 경사하강법으로 찾았다.")
else:
    print("아직 멀다. TODO 3 (업데이트) 을 채웠는지, 부호(-)가 맞는지 확인하세요.")

# 도전 1: LR 을 0.005, 1.05 로 바꿔서 손실이 어떻게 변하는지 보기
# 도전 2: 정규화 줄(x = ..., y = ...)을 지우고 원래 숫자로 학습하면? (LR 을 얼마로 줄여야 하나)
