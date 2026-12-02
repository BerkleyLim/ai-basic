"""
실습 01: LLM 요청 로그로 "일별 운영 리포트" 만들기
정답본. 먼저 ../ex01_log_report.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/01-data/practice/solutions/ex01_log_report.py)

할 일: TODO 를 채워서 일별 요청 수 · p95 지연 · 에러율(%) · 총 토큰 표를 완성한다.
막히면: 90-extra/01-data/02_pandas_request_log.py 참고 (groupby, quantile, 에러율 계산이 다 있다)
정답: 90-extra/01-data/practice/solutions/ex01_log_report.py
실행: python 90-extra/01-data/practice/ex01_log_report.py

예제와 다른 점 (의도된 변형): 예제 02 의 4번은 '시간(1h)' 단위로 에러율을 보고, 실습은 '날짜' 단위로 묶는다.
  5xx 정의(status >= 500)와 총 토큰(prompt + completion) 정의는 예제와 같다.
  그래서 장애가 있던 날 = 예제 4번에서 찾은 장애 시간이 들어 있는 날이 나와야 한다.

기대 결과 (정답본 실행 값)
  - 14일치 표. 평일 요청 약 620~680건/일, 주말 약 210건/일, 평소 p95 약 6,500ms
  - 에러율 최고: 2026-11-11 (2.63%), 그 날 p95 11,325ms  ← 예제 4번의 장애 시간 '11-11 14시' 가 있는 날
"""

import sys
from pathlib import Path

import pandas as pd

EXTRA = next(p for p in Path(__file__).resolve().parents if p.name == "90-extra")
sys.path.append(str(EXTRA))  # 90-extra/sample_data.py
from sample_data import make_request_log  # noqa: E402

log = make_request_log()
log["date"] = log["ts"].dt.date
log["total_tokens"] = log["prompt_tokens"] + log["completion_tokens"]

# TODO 1: 5xx 에러 여부 컬럼 만들기 (status 가 500 이상이면 True)
#   힌트: log["status"] >= 500
log["is_error"] = log["status"] >= 500

# TODO 2: 날짜별로 묶어서 요청 수, p95 지연, 에러율, 총 토큰을 한 번에 집계
#   SQL: SELECT date, COUNT(*), PERCENTILE_CONT(0.95)..., AVG(is_error), SUM(total_tokens) GROUP BY date
#   힌트: log.groupby("date").agg(requests=("ts", "count"), p95_ms=("latency_ms", lambda s: s.quantile(0.95)), ...)
daily = log.groupby("date").agg(
    requests=("ts", "count"),
    p95_ms=("latency_ms", lambda s: s.quantile(0.95)),
    error_rate=("is_error", "mean"),
    total_tokens=("total_tokens", "sum"),
)

if log["is_error"].isna().all() or daily is None:
    print("TODO 1, 2 를 채우세요. (정답본: 90-extra/01-data/practice/solutions/ex01_log_report.py)")
    sys.exit(0)

daily["error_rate"] = (daily["error_rate"] * 100).round(2)
print(daily.round({"p95_ms": 0}).to_string())

# TODO 3: 에러율이 가장 높은 날 1개를 찾아 출력 (그 날이 장애가 있던 날)
#   힌트: daily["error_rate"].idxmax()
worst_day = daily["error_rate"].idxmax()

if worst_day is None:
    print("\nTODO 3 을 채우세요.")
else:
    print(f"\n에러율 최고: {worst_day}  ({daily.loc[worst_day, 'error_rate']}%) → 이 날 몇 시에 무슨 일이 있었나 02 예제 4번으로 확인")

# 도전: 평일/주말을 나눠 p95 와 요청 수를 비교해 보자 (pd.to_datetime(daily.index).day_of_week >= 5)
