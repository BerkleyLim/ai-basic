"""실습 2: 계절성 기준선(중앙값 + MAD) 으로 robust z 만들기
정답본. 먼저 ../ex02_seasonal.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/05-anomaly-aiops/practice/solutions/ex02_seasonal.py)

할 일: 과거 같은 요일유형·같은 시각 값들의 '중앙값' 과 'MAD' 를 구하고 robust z 를 계산한다.
       그리고 15분(3포인트) 연속 규칙을 적용해 오탐이 얼마나 줄어드는지 본다.
막히면: 90-extra/05-anomaly-aiops/common.py 의 seasonal_baseline(), 02_seasonal_baseline.py 참고
정답: 90-extra/05-anomaly-aiops/practice/solutions/ex02_seasonal.py
실행: python 90-extra/05-anomaly-aiops/practice/ex02_seasonal.py

예제와 같은 설정: 같은 요일유형 과거 8일, 앞뒤 1칸(±5분) 묶기(pool=1), 1.4826 × MAD, scale 바닥 50, Z_LIMIT 4.
  → 첫 행이 02_seasonal_baseline.py 의 '계절성 z (지연만)' 행과 같아야 한다.
예제와 다른 점: 예제는 15분 연속 규칙을 '지연 OR GPU' 알람에 건다. 실습은 지연만 쓰므로 둘째 행은 예제에 없는 행이다
  (GPU 를 합치는 건 아래 '도전').

기대 결과 (정답본 실행 값)
  - 계절성 z (지연만): spike 0분, stuck 놓침, drift 5시간 후, night 0분, 오탐 11건, 정밀도 0.98, 재현율 0.77
    (02_seasonal_baseline.py 의 '계절성 z (지연만)' 행과 같음)
  - + 15분 연속 규칙 : spike·night 10분 후, drift 9시간 후, 오탐 0건, 정밀도 1.00, 재현율 0.69 (예제에 없는 행)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

CHAPTER = next(p for p in Path(__file__).resolve().parents if p.name == "05-anomaly-aiops")
sys.path.insert(0, str(CHAPTER))  # 05 장 폴더 → common import

from common import evaluate, load_metrics, min_duration, print_header  # noqa: E402

Z_LIMIT = 4.0
PER_DAY = 288  # 하루 = 5분 × 288칸

df = load_metrics()
days = pd.DatetimeIndex(df["ts"].dt.normalize().unique())
weekend = days.day_of_week >= 5
M = df["latency_p95_ms"].to_numpy().reshape(len(days), PER_DAY)   # 행 = 날짜, 열 = 하루 중 칸

median = np.full_like(M, np.nan)
scale = np.full_like(M, np.nan)
todo_left = False
for d in range(len(days)):
    # 같은 요일유형(평일/주말)의 '과거' 날짜만, 최근 8일
    hist = [p for p in range(d) if weekend[p] == weekend[d]][-8:]
    if len(hist) < 2:
        continue
    H = M[hist]                       # (과거 날짜 수, 288)
    # 앞뒤 1칸(±5분)도 같은 시각으로 보고 표본을 3배로 (common.seasonal_baseline 의 pool=1 과 같음)
    pooled = np.vstack([np.roll(H, k, axis=1) for k in (-1, 0, 1)])   # (과거 날짜 수 × 3, 288)

    # TODO 1: 칸(열)별 중앙값.  힌트: np.median(pooled, axis=0)
    m = np.median(pooled, axis=0)
    # TODO 2: 칸별 MAD = |pooled - m| 의 중앙값, 그리고 scale = 1.4826 × MAD
    s = 1.4826 * np.median(np.abs(pooled - m), axis=0)

    if m is None or s is None:
        todo_left = True
        break
    median[d], scale[d] = m, s

if todo_left:
    print("TODO 1~2 를 채우세요. (정답본: 90-extra/05-anomaly-aiops/practice/solutions/ex02_seasonal.py)")
    sys.exit(0)

# TODO 3: robust z = (지금 값 - 기준선) / scale.  scale 이 너무 작으면 z 가 폭발하니 최소 50 으로 (np.maximum)
z = (M - median) / np.maximum(scale, 50)
if z is None:
    print("TODO 3 을 채우세요.")
    sys.exit(0)

alarm = pd.Series(z.ravel() > Z_LIMIT)
print_header()
evaluate(df, alarm, "계절성 z (지연만)")
evaluate(df, min_duration(alarm, 3), "  + 15분 연속 규칙")
print("\n확인: night 는 0분 후, drift 는 하루 안에(5시간 후) 잡혀야 한다. 오탐은 11건 → 15분 연속 규칙 후 0건.")
print("      stuck 은 지연만 봐서 15분 연속 규칙에선 놓친다 (규칙 없이는 우연히 한 포인트 걸릴 수 있다).")
print("도전: GPU 사용률도 같은 방식으로 기준선을 만들고 |z| > 4 를 OR 로 합쳐 stuck 까지 잡아 보기.")
