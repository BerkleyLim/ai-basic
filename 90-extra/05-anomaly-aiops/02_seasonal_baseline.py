"""
02. 계절성 기준선: "지난주 같은 요일유형·같은 시각" 과 비교하면 새벽 이상과 서서히 오르는 drift 가 보인다

배우는 것
- 계절성(seasonality): 매일·매주 반복되는 패턴. 점심엔 바쁘고 새벽엔 한가한 것은 '정상' 이다.
- 기준선 = 과거 같은 요일유형(평일/주말) · 같은 시각 값들의 중앙값.  잔차 = 지금 값 - 기준선.
- robust z = 잔차 / (1.4826 × MAD).  MAD(중앙값 절대 편차) 는 표준편차의 '이상치에 덜 흔들리는' 버전.
- 지연(위로 튐) 과 GPU 사용률(위·아래 모두) 을 각각 기준선과 비교 → stuck(GPU 0) 도 보인다.
- 최소 지속 시간: 3포인트(15분) 연속일 때만 알람 = Prometheus 의 `for: 15m`. 오탐이 얼마나 줄고 얼마나 늦어지나.

준비: conda activate ai-basic
실행: python 90-extra/05-anomaly-aiops/02_seasonal_baseline.py
결과 그림: 90-extra/05-anomaly-aiops/out/02_seasonal_baseline.png
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import OUT, evaluate, load_metrics, min_duration, print_header, seasonal_baseline, setup_plot

Z_LIMIT = 4.0
FOR_POINTS = 3   # 15분

df = load_metrics()

# ── 1. 기준선 만들기 (지표별) ────────────────────────────────────────────────
lat_med, lat_scale = seasonal_baseline(df["latency_p95_ms"], df["ts"])
gpu_med, gpu_scale = seasonal_baseline(df["gpu_util"], df["ts"])

# scale 이 너무 작으면(값이 거의 안 변하는 칸) 작은 흔들림에도 z 가 폭발한다 → 바닥값을 둔다
z_lat = (df["latency_p95_ms"] - lat_med) / lat_scale.clip(lower=50)
z_gpu = (df["gpu_util"] - gpu_med) / gpu_scale.clip(lower=3)

sample = df["ts"] == pd.Timestamp("2026-11-18 12:00")
i = int(np.flatnonzero(sample)[0])
print("기준선 예시 (2026-11-18 수 12:00)")
print(f"  지연  지금 {df.latency_p95_ms[i]:.0f}ms  기준선 {lat_med[i]:.0f}ms  scale {lat_scale[i]:.0f}  → z {z_lat[i]:+.1f}")
print(f"  GPU   지금 {df.gpu_util[i]:.0f}%    기준선 {gpu_med[i]:.0f}%    scale {gpu_scale[i]:.1f}  → z {z_gpu[i]:+.1f}")
print("  → 점심 2,400ms 는 '점심 기준선' 과 비교하니 정상(z≈0). 고정 임계값과 달리 시간대마다 기준이 다르다.\n")

alarm_lat = z_lat > Z_LIMIT
alarm_gpu = z_gpu.abs() > Z_LIMIT
alarm_any = alarm_lat | alarm_gpu

# ── 2. 채점: 지표별, 합친 것, 최소 지속 시간 전/후 ───────────────────────────
print("채점 (둘째 주부터, 칸 = 이상 시작 후 첫 알람까지 걸린 시간)")
print_header()
evaluate(df, alarm_lat, "계절성 z (지연만)")
evaluate(df, alarm_gpu, "계절성 z (GPU만)")
r_raw = evaluate(df, alarm_any, "계절성 z (지연 OR GPU)")
r_for = evaluate(df, min_duration(alarm_any, FOR_POINTS), f"  + {FOR_POINTS}포인트(15분) 연속 규칙")
print(f"""
그래서 뭘 봐야 하나
- night: 새벽 기준선(지연 ~1,150ms, GPU ~15%) 과 비교하니 시작하자마자 잡힌다. 고정 임계값 3000 은 끝까지 못 잡았다.
- drift: 같은 시각 과거값과 비교하니 하루 안에 잡힌다 (고정 3000 은 하루 넘게 걸렸다).
- stuck: 지연만 보면 못 보고, GPU 를 '같은 시각 기준선' 과 비교하면 바로 보인다. → 지표를 여러 개 봐야 하는 이유.
- 15분 연속 규칙: 오탐 {r_raw['false_alarms']}건 → {r_for['false_alarms']}건, 대신 탐지가 10분씩 늦어진다. 운영에선 거의 항상 이득.
""")

# ── 3. 그림: night 과 drift 구간의 기준선과 잔차 z ─────────────────────────────
plt = setup_plot()
fig, axes = plt.subplots(2, 2, figsize=(14, 8), sharex="col")
for col, (kind, pad) in enumerate([("night", 10), ("drift", 12)]):
    w = df["anomaly_kind"] == kind
    t0 = df.loc[w, "ts"].min() - pd.Timedelta(hours=pad)
    t1 = df.loc[w, "ts"].max() + pd.Timedelta(hours=pad)
    v = (df["ts"] >= t0) & (df["ts"] <= t1)
    ax = axes[0, col]
    ax.plot(df.loc[v, "ts"], df.loc[v, "latency_p95_ms"], lw=0.8, color="#444", label="p95 지연")
    ax.plot(df.loc[v, "ts"], lat_med[v], lw=1.2, color="seagreen", label="계절성 기준선 (과거 같은 시각 중앙값)")
    ax.fill_between(df.loc[v, "ts"], lat_med[v] - Z_LIMIT * lat_scale[v], lat_med[v] + Z_LIMIT * lat_scale[v],
                    color="seagreen", alpha=0.15, label=f"기준선 ± {Z_LIMIT:.0f}×scale")
    ax.axvspan(df.loc[w, "ts"].min(), df.loc[w, "ts"].max(), color="purple", alpha=0.08)
    ax.set_title(f"{kind}: 지연 vs 기준선")
    ax.legend(loc="upper left", fontsize=8)
    ax = axes[1, col]
    ax.plot(df.loc[v, "ts"], z_lat[v], lw=0.8, color="crimson", label="지연 z")
    ax.plot(df.loc[v, "ts"], z_gpu[v], lw=0.8, color="steelblue", label="GPU z")
    ax.axhline(Z_LIMIT, color="red", ls="--", lw=1)
    ax.axhline(-Z_LIMIT, color="red", ls="--", lw=1)
    ax.axvspan(df.loc[w, "ts"].min(), df.loc[w, "ts"].max(), color="purple", alpha=0.08)
    ax.set_ylim(-15, 30)
    ax.set_title(f"{kind}: 잔차 z (±{Z_LIMIT:.0f} 밖이면 알람)")
    ax.legend(loc="upper left", fontsize=8)
fig.tight_layout()
path = OUT / "02_seasonal_baseline.png"
fig.savefig(path, dpi=110)
print(f"그림 저장: {path.relative_to(OUT.parent.parent.parent)}")
