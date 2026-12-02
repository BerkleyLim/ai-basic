"""실습 1: 롤링 z-score 알람 직접 만들기
정답본. 먼저 ../ex01_rolling_zscore.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/05-anomaly-aiops/practice/solutions/ex01_rolling_zscore.py)

할 일: 최근 1시간(12포인트) 평균·표준편차로 z-score 를 계산하고, z > 4 인 포인트를 알람으로 만든다.
       그 다음 창 크기(WINDOW)와 Z_LIMIT 를 바꿔 보며 오탐 건수와 drift 탐지가 어떻게 변하는지 본다.
막히면: 90-extra/05-anomaly-aiops/01_threshold_vs_zscore.py 의 '2. 롤링 z-score' 참고
정답: 90-extra/05-anomaly-aiops/practice/solutions/ex01_rolling_zscore.py
실행: python 90-extra/05-anomaly-aiops/practice/ex01_rolling_zscore.py

예제와 같은 설정: WINDOW 12, Z_LIMIT 4, shift(1), 채점은 common.evaluate (둘째 주부터).
  → '롤링 z' 행이 01_threshold_vs_zscore.py 의 '롤링 z > 4 (창 1시간)' 행과 같아야 한다.

기대 결과 (정답본 실행 값)
  - 롤링 z (창 12): spike 0분 후, stuck 놓침, drift 놓침, night 0분 후, 오탐 12건, 정밀도 0.14, 재현율 0.00
    (01_threshold_vs_zscore.py 의 '롤링 z > 4 (창 1시간)' 행과 같음)
"""

import sys
from pathlib import Path

CHAPTER = next(p for p in Path(__file__).resolve().parents if p.name == "05-anomaly-aiops")
sys.path.insert(0, str(CHAPTER))  # 05 장 폴더 → common import

from common import evaluate, load_metrics, print_header  # noqa: E402

WINDOW = 12      # 1시간. 도전: 72(6시간), 288(하루) 로 바꿔 보기
Z_LIMIT = 4.0    # 도전: 3.0 으로 낮추면 오탐이 몇 건이 되나

df = load_metrics()
lat = df["latency_p95_ms"]

# TODO 1: 최근 WINDOW 개의 평균과 표준편차 (힌트: lat.rolling(WINDOW).mean())
#         주의: 지금 값이 기준에 섞이지 않게 .shift(1) 로 한 칸 밀어야 한다
mean_w = lat.rolling(WINDOW).mean().shift(1)
std_w = lat.rolling(WINDOW).std().shift(1)

# TODO 2: z-score = (지금 값 - 평균) / 표준편차
z = (lat - mean_w) / std_w

# TODO 3: 알람 = z 가 Z_LIMIT 보다 큰 포인트 (지연은 올라갈 때만 문제)
alarm = z > Z_LIMIT

if alarm is None:
    print("TODO 1~3 을 채우세요. (정답본: 90-extra/05-anomaly-aiops/practice/solutions/ex01_rolling_zscore.py)")
    sys.exit(0)

print(f"창 {WINDOW}포인트({WINDOW * 5}분), z > {Z_LIMIT}")
print_header()
evaluate(df, lat > 3000, "고정 임계값 > 3000ms")
evaluate(df, alarm, f"롤링 z (창 {WINDOW})")
print("\n확인: 정답 예제와 같은 설정이면 spike·night 는 0분 후, drift·stuck 은 놓침이 나와야 한다.")
print("생각해 보기: 창을 하루(288)로 늘리면 drift 를 잡을까? 대신 무엇이 나빠지나? (힌트: 하루 주기 자체가 z 를 키운다)")
