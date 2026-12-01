"""실습 2: 계절성 기준선(중앙값 + MAD) 으로 robust z 만들기

할 일: 과거 같은 요일유형·같은 시각 값들의 '중앙값' 과 'MAD' 를 구하고 robust z 를 계산한다.
       그리고 15분(3포인트) 연속 규칙을 적용해 오탐이 얼마나 줄어드는지 본다.
막히면: ../common.py 의 seasonal_baseline(), ../02_seasonal_baseline.py 참고 (정답)
실행: python 90-extra/05-anomaly-aiops/practice/ex02_seasonal.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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

    # TODO 1: 칸(열)별 중앙값.  힌트: np.median(H, axis=0)
    m = None
    # TODO 2: 칸별 MAD = |H - m| 의 중앙값, 그리고 scale = 1.4826 × MAD
    s = None

    if m is None or s is None:
        todo_left = True
        break
    median[d], scale[d] = m, s

if todo_left:
    print("TODO 1~2 를 채우세요. (정답: 90-extra/05-anomaly-aiops/common.py 의 seasonal_baseline)")
    sys.exit(0)

# TODO 3: robust z = (지금 값 - 기준선) / scale.  scale 이 너무 작으면 z 가 폭발하니 최소 50 으로 (np.maximum)
z = None
if z is None:
    print("TODO 3 을 채우세요.")
    sys.exit(0)

alarm = pd.Series(z.ravel() > Z_LIMIT)
print_header()
evaluate(df, alarm, "계절성 z (지연만, ±0칸)")
evaluate(df, min_duration(alarm, 3), "  + 15분 연속 규칙")
print("\n확인: night 는 0분 후, drift 는 하루 안에(약 4시간) 잡혀야 한다. 오탐은 35건 → 15분 연속 규칙 후 0건.")
print("      stuck 은 지연만 봐서 15분 연속 규칙에선 놓친다 (규칙 없이는 우연히 한 포인트 걸릴 수 있다).")
print("도전: GPU 사용률도 같은 방식으로 기준선을 만들고 |z| > 4 를 OR 로 합쳐 stuck 까지 잡아 보기.")
