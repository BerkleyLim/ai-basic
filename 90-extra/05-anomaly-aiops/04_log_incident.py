"""
04. 요청 로그 → 5분 집계 → 장애 구간 자동 발견 → 알람 메시지 만들기

배우는 것
- 운영에서 가장 흔한 입력은 '지표' 가 아니라 '요청 로그' 다. 먼저 5분 단위로 집계해 지표로 만든다
  (요청 수, 5xx 에러율, p95 지연). Prometheus 가 하는 일을 pandas 로 흉내 낸다.
- 02 의 계절성 기준선(같은 요일유형·같은 시각 과거 중앙값)을 p95 지연에 적용하고, 에러율은 고정 규칙으로 본다.
  에러율은 평소 거의 0% 라서 고정 임계값이 잘 맞는다 → "지표마다 맞는 방법이 다르다"
- 요청이 적은 칸(5분에 몇 건)은 p95·에러율이 크게 흔들린다 → 5분마다 찍되 '최근 15분 창' 으로 계산 + 최소 요청 수 조건.
- 연속 알람 칸을 하나의 '장애' 로 묶고, 사람이 읽을 알람 메시지(Slack 흉내)를 만든다. 실제 전송은 하지 않는다.

준비: conda activate ai-basic
실행: python 90-extra/05-anomaly-aiops/04_log_incident.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import make_request_log, min_duration, seasonal_baseline

Z_LIMIT = 4.0
MIN_REQUESTS = 10      # 최근 15분에 10건 미만이면 p95·에러율을 믿지 않는다 (새벽·주말)
ERROR_RATE = 0.10      # 5xx 10% 이상
FOR_POINTS = 3         # 15분 연속

log = make_request_log()
print(f"요청 로그 {len(log):,}건  ({log['ts'].min():%m-%d} ~ {log['ts'].max():%m-%d}, 1행 = LLM 요청 1건)")

# ── 1. 5분 집계 (빈 칸도 0건으로 채워야 '하루 288칸' 모양이 맞는다) ──────────────
log["is_5xx"] = log["status"] >= 500
start = log["ts"].min().normalize()
end = log["ts"].max().normalize() + pd.Timedelta(days=1)
grid = pd.date_range(start, end, freq="5min", inclusive="left")
log["bin"] = log["ts"].dt.floor("5min")
g = log.groupby("bin")
agg = pd.DataFrame({
    "requests": g.size(),
    "errors_5xx": g["is_5xx"].sum(),
}).reindex(grid, fill_value=0).rename_axis("ts").reset_index()
print(f"5분 집계 {len(agg):,}칸.  평일 낮(9~18시) 한 칸 평균 "
      f"{agg.loc[agg.ts.dt.hour.between(9, 17) & (agg.ts.dt.day_of_week < 5), 'requests'].mean():.1f}건, "
      f"새벽 한 칸 평균 {agg.loc[agg.ts.dt.hour < 6, 'requests'].mean():.1f}건")
print("  → 5분 한 칸에 몇 건뿐이면 p95 는 사실상 '가장 느린 1건' 이다. 그래서 칸은 5분마다 찍되,")
print("    값은 '최근 15분 창' 으로 계산한다 (Prometheus 의 histogram_quantile(0.95, rate(...[15m])) 와 같은 방식).\n")

# 최근 15분 창(지금 칸 + 앞 2칸)의 요청들로 p95·에러율 계산
lat_by_bin = log.groupby("bin")["latency_ms"].apply(list).reindex(grid)
lat_lists = [x if isinstance(x, list) else [] for x in lat_by_bin]
p95 = []
for i in range(len(grid)):
    window = lat_lists[max(0, i - 2)] + lat_lists[max(0, i - 1)] + lat_lists[i] if i >= 2 else lat_lists[i]
    p95.append(np.percentile(window, 95) if window else np.nan)
agg["req_15m"] = agg["requests"].rolling(3, min_periods=1).sum()
agg["err_15m"] = agg["errors_5xx"].rolling(3, min_periods=1).sum()
agg["p95_ms"] = p95
agg["error_rate"] = agg["err_15m"] / agg["req_15m"].where(agg["req_15m"] > 0)

# ── 2. 기준선 + 규칙 ────────────────────────────────────────────────────────
# 요청이 적은 창의 p95 는 믿지 않는다 → 기준선 계산에서도 빼 둔다 (NaN 은 중앙값 계산에서 제외)
enough = agg["req_15m"] >= MIN_REQUESTS
p95_trusted = agg["p95_ms"].where(enough)
med, scale = seasonal_baseline(p95_trusted, agg["ts"], pool=2)
agg["p95_base"] = med
agg["z_p95"] = (p95_trusted - med) / scale.clip(lower=100)

rule_latency = enough & (agg["z_p95"] > Z_LIMIT)
rule_error = enough & (agg["error_rate"] >= ERROR_RATE)
raw = rule_latency | rule_error
agg["alarm"] = min_duration(raw, FOR_POINTS)

print(f"규칙: (p95 계절성 z > {Z_LIMIT:.0f}  OR  5xx 에러율 ≥ {ERROR_RATE:.0%}) AND 최근 15분 요청 ≥ {MIN_REQUESTS}건, {FOR_POINTS}칸(15분) 연속")
print(f"  한 칸이라도 규칙에 걸린 칸: {int(raw.sum())}칸  →  15분 연속 조건 후 알람 칸: {int(agg['alarm'].sum())}칸")
print("  → 15분 연속 조건이 '한 칸 튐' 을 걸러 준다.\n")

# ── 3. 알람 칸 → 장애 묶기 (중간에 30분 이하로 끊기면 같은 장애. Alertmanager 의 group_interval 과 비슷한 역할) ──────────────────
alarm_idx = agg.index[agg["alarm"]].tolist()
incidents: list[list[int]] = []
for i in alarm_idx:
    if incidents and i - incidents[-1][-1] <= 6:
        incidents[-1].append(i)
    else:
        incidents.append([i])
print(f"발견한 장애: {len(incidents)}건 (정답: 마지막 주 수요일 11-11 14:00~15:00 1건)\n")


def alert_message(idx: list[int]) -> str:
    """사람이 바로 판단할 수 있게: 언제부터, 얼마나 나쁜지(평소 대비), 영향 범위, 다음 행동(런북)."""
    fire = agg.loc[idx[0]]
    # 실제 시작: 알람이 울리기 직전의 연속 규칙 위반 칸까지 거슬러 올라간다 (for: 15m 만큼 늦게 울리므로)
    first = idx[0]
    while first > 0 and raw.iloc[first - 1]:
        first -= 1
    span = agg.loc[first: idx[-1]]
    worst = span.loc[span["p95_ms"].idxmax()]
    base_err = agg.loc[~agg.index.isin(span.index) & enough, "errors_5xx"].sum() / agg.loc[
        ~agg.index.isin(span.index) & enough, "requests"].sum()
    end_ts = span["ts"].iloc[-1] + pd.Timedelta(minutes=5)
    return "\n".join([
        "🚨 [ALERT][LLM 게이트웨이] p95 지연·5xx 에러 급증 (자동 탐지)",
        f"• 알람 시각: {fire['ts']:%Y-%m-%d %H:%M}  (조건 15분 연속 충족)",
        f"• 이상 구간: {span['ts'].iloc[0]:%H:%M} ~ {end_ts:%H:%M}  ({len(span) * 5}분)",
        f"• p95 지연: 최대 {worst['p95_ms']:,.0f}ms  (평소 같은 시각 {worst['p95_base']:,.0f}ms 의 {worst['p95_ms'] / worst['p95_base']:.1f}배)",
        f"• 5xx 에러율: 구간 평균 {span['errors_5xx'].sum() / span['requests'].sum():.1%}  (평소 {base_err:.2%})",
        f"• 영향 요청: {span['requests'].sum():,}건 중 5xx {span['errors_5xx'].sum():,}건",
        "• 런북: 07-llmops '갑자기 느려짐' → 큐 길이·TTFT 대시보드, nvidia-smi, 최근 배포/모델 변경 확인",
    ])


for idx in incidents:
    print(alert_message(idx))
    print()

if incidents:
    print("그래서 뭘 봐야 하나")
    print("- 알람 메시지에 '평소 대비 몇 배' 가 있으면 받는 사람이 심각도를 바로 판단한다. 절대값만 주면 다시 대시보드를 열어야 한다.")
    print("- 알람 시각은 규칙 위반이 시작된 칸보다 10분 늦다 (15분 연속 조건). 이게 for: 의 비용이다.")
    print("- 묶기를 안 하면 장애 하나에 알람이 여러 통 온다. 중간에 잠깐 정상으로 보여도 30분 안이면 같은 장애로 본다.")
