"""
실습 01: LLM 요청 로그로 "일별 운영 리포트" 만들기

할 일: TODO 를 채워서 일별 요청 수 · p95 지연 · 에러율(%) · 총 토큰 표를 완성한다.
막히면: ../02_pandas_request_log.py 참고 (groupby, quantile, 에러율 계산이 다 있다)
실행: python 90-extra/01-data/practice/ex01_log_report.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))  # 90-extra/sample_data.py
from sample_data import make_request_log  # noqa: E402

log = make_request_log()
log["date"] = log["ts"].dt.date
log["total_tokens"] = log["prompt_tokens"] + log["completion_tokens"]

# TODO 1: 5xx 에러 여부 컬럼 만들기 (status 가 500 이상이면 True)
#   힌트: log["status"] >= 500
log["is_error"] = None

# TODO 2: 날짜별로 묶어서 요청 수, p95 지연, 에러율, 총 토큰을 한 번에 집계
#   SQL: SELECT date, COUNT(*), PERCENTILE_CONT(0.95)..., AVG(is_error), SUM(total_tokens) GROUP BY date
#   힌트: log.groupby("date").agg(requests=("ts", "count"), p95_ms=("latency_ms", lambda s: s.quantile(0.95)), ...)
daily = None

if log["is_error"].isna().all() or daily is None:
    print("TODO 1, 2 를 채우세요. (정답: 90-extra/01-data/02_pandas_request_log.py 의 4, 5번)")
    sys.exit(0)

daily["error_rate"] = (daily["error_rate"] * 100).round(2)
print(daily.round({"p95_ms": 0}).to_string())

# TODO 3: 에러율이 가장 높은 날 1개를 찾아 출력 (그 날이 장애가 있던 날)
#   힌트: daily["error_rate"].idxmax()
worst_day = None

if worst_day is None:
    print("\nTODO 3 을 채우세요.")
else:
    print(f"\n에러율 최고: {worst_day}  ({daily.loc[worst_day, 'error_rate']}%) → 이 날 몇 시에 무슨 일이 있었나 02 예제 4번으로 확인")

# 도전: 평일/주말을 나눠 p95 와 요청 수를 비교해 보자 (pd.to_datetime(daily.index).day_of_week >= 5)
