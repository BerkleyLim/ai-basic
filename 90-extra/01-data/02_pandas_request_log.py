"""
02. Pandas 로 LLM 요청 로그 분석하기 (운영 질문에 답하기)

배우는 것
- DataFrame = 표 (Java 로 치면 List<Map<String,Object>> 또는 JDBC ResultSet). Series = 열 하나.
- groupby = SQL GROUP BY, agg = 집계 함수(COUNT, AVG ...), 불리언 필터 = WHERE
- 평균 대신 p50/p95 (백분위수) 로 지연을 보는 이유
- 시간대별 에러율에서 장애 구간 찾기, 사용자별 토큰 사용량 TOP 5
- 시간대별 요청 수 + p95 그림을 out/ 에 저장

준비: conda activate ai-basic
실행: python 90-extra/01-data/02_pandas_request_log.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 화면에 띄우지 않고 파일로만 저장
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))  # 90-extra/sample_data.py import 용
from sample_data import make_request_log  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "AppleGothic"   # 한글 폰트 (없으면 경고만 나고 계속 진행)
plt.rcParams["axes.unicode_minus"] = False
pd.set_option("display.width", 120)


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def p95(s: pd.Series) -> float:
    return s.quantile(0.95)


# ── 0. 데이터 훑어보기 ───────────────────────────────────────────────────────
log = make_request_log()
title("0. 데이터 훑어보기")
print(f"행 {len(log):,}개, 기간 {log['ts'].min():%Y-%m-%d} ~ {log['ts'].max():%Y-%m-%d}")
print(log.head(3).to_string())
print(log.dtypes.to_string())
print("→ 컬럼 = 엔티티 필드, 행 = 요청 1건. ts 는 datetime 타입이라 .dt.hour 같은 걸 쓸 수 있다")

# ── 1. 엔드포인트별 요청 수 · 지연 ───────────────────────────────────────────
title("1. 엔드포인트별 요청 수와 지연 (평균 vs p50 vs p95)")
# SQL: SELECT endpoint, COUNT(*), AVG(latency_ms),
#             PERCENTILE_CONT(0.5)  WITHIN GROUP (ORDER BY latency_ms),
#             PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms)
#      FROM log GROUP BY endpoint;
by_ep = log.groupby("endpoint")["latency_ms"].agg(
    requests="count", mean="mean", p50="median", p95=p95
).round(0)
print(by_ep.to_string())
print("→ /classify 는 출력 토큰이 적어 빠르다. 지연은 '출력 토큰 수' 가 좌우한다 (토큰을 하나씩 생성하니까)")
print("→ 평균은 p50 보다 크다: 느린 요청 몇 개가 평균을 끌어올린다. 사용자 체감은 p95 로 본다")

# ── 2. 시간대별 요청 수 ──────────────────────────────────────────────────────
title("2. 시간대(0~23시)별 평균 요청 수")
log["date"] = log["ts"].dt.date
log["hour"] = log["ts"].dt.hour
# SQL: SELECT hour, COUNT(*) / COUNT(DISTINCT date) FROM log GROUP BY hour
per_hour = log.groupby("hour").size() / log["date"].nunique()
print(per_hour.round(1).to_frame("하루 평균 요청").T.to_string())
print("→ 9~18시에 몰린다. GPU 용량은 '하루 평균' 이 아니라 '바쁜 시간' 기준으로 잡아야 한다")

# ── 3. 상태코드 비율 ────────────────────────────────────────────────────────
title("3. 상태코드 비율")
# SQL: SELECT status, COUNT(*) * 100.0 / SUM(COUNT(*)) OVER () FROM log GROUP BY status
status_ratio = log["status"].value_counts(normalize=True).mul(100).round(2)
print(status_ratio.to_frame("비율(%)").to_string())
print("→ 전체로 보면 에러가 조금뿐이라 '괜찮아 보인다'. 그래서 시간 단위로 쪼개 봐야 한다 (다음)")

# ── 4. 에러율이 튄 시간 찾기 (장애 구간) ─────────────────────────────────────
title("4. 시간 단위 에러율 · p95 → 장애 구간 찾기")
log["is_error"] = log["status"] >= 500
# SQL: SELECT date_trunc('hour', ts), COUNT(*), AVG(is_error), PERCENTILE(...)
#      FROM log GROUP BY 1 HAVING AVG(is_error) > 0.05 ORDER BY 1
hourly = log.set_index("ts").resample("1h").agg(
    {"latency_ms": ["count", p95], "is_error": "mean"}
)
hourly.columns = ["requests", "p95_ms", "error_rate"]
bad = hourly[hourly["error_rate"] > 0.05]       # HAVING 에 해당
print(bad.assign(error_rate=(bad["error_rate"] * 100).round(1)).to_string())
print(f"→ 평소 p95 는 {hourly['p95_ms'].median():,.0f}ms. 요청이 많은데 p95 가 수 배 + 에러율 20%↑ 인 시간이 진짜 장애 구간")
print("→ 나머지는 요청이 적은 시간(8~26건)에 1~2건 실패한 것 (분모가 작으면 비율이 튄다)")
real = hourly[(hourly["error_rate"] > 0.05) & (hourly["requests"] >= 30)]   # HAVING ... AND COUNT(*) >= 30
print(f"→ 요청 수 조건(>= 30건)을 같이 걸면 남는 시간: {[f'{t:%m-%d %H시}' for t in real.index]}")
print("→ 운영에선 이 쿼리가 대시보드/알람 규칙이 된다 (05 장에서 '평소 대비' 로 자동화)")

# ── 5. 사용자별 토큰 사용량 TOP 5 ────────────────────────────────────────────
title("5. 사용자별 토큰 사용량 TOP 5")
log["total_tokens"] = log["prompt_tokens"] + log["completion_tokens"]
# SQL: SELECT user_id, COUNT(*), SUM(total_tokens) FROM log
#      GROUP BY user_id ORDER BY 3 DESC LIMIT 5
top_users = (
    log.groupby("user_id")
    .agg(requests=("ts", "count"), total_tokens=("total_tokens", "sum"))
    .sort_values("total_tokens", ascending=False)
    .head(5)
)
print(top_users.to_string())
share = top_users["total_tokens"].sum() / log["total_tokens"].sum() * 100
print(f"→ 상위 5명이 전체 토큰의 {share:.1f}%. 사용자 300명이면 균등할 때 1.7% 정도라 특정 사용자 쏠림은 없다")
print("  (실서비스에선 여기서 튀는 사용자가 있으면 rate limit / 할당량 정책을 검토)")

# ── 6. 그림 저장 ────────────────────────────────────────────────────────────
fig, ax1 = plt.subplots(figsize=(12, 4))
ax1.bar(hourly.index, hourly["requests"], width=0.035, color="#9db4d6", label="시간당 요청 수")
ax1.set_ylabel("요청 수")
ax2 = ax1.twinx()
ax2.plot(hourly.index, hourly["p95_ms"], color="#c0392b", linewidth=1.2, label="p95 지연(ms)")
ax2.set_ylabel("p95 지연 (ms)")
ax1.set_title("시간대별 요청 수와 p95 지연 (빨간 선이 튄 곳 = 장애 구간)")
fig.legend(loc="upper left")
fig.tight_layout()
path = OUT / "hourly_requests_p95.png"
fig.savefig(path, dpi=120)
print(f"\n그림 저장: {path.relative_to(HERE.parent.parent)}  → 막대(요청)는 평소와 비슷한데 선(p95)만 튄 곳을 찾아보자")
