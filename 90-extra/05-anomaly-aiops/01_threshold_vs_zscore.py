"""
01. 고정 임계값 vs 롤링 z-score: 가장 흔한 두 알람 규칙을 같은 데이터로 채점한다

배우는 것
- 고정 임계값(latency > 3000ms): 이해하기 쉽고 오탐이 적지만, "평소보다 이상한데 숫자는 낮은" 이상을 놓친다.
- 임계값을 낮추면(2500ms) 더 잡지만 평일 점심마다 울린다 → 알람 피로. (정밀도 ↔ 재현율 트레이드오프)
- 롤링 z-score: "최근 1시간 평균에서 표준편차 몇 배 벗어났나". 갑작스러운 변화엔 강하고, 서서히 오르는 drift 엔 약하다.
  z = (지금 값 - 최근 평균) / 최근 표준편차.  z=4 → "평소 흔들림의 4배만큼 벗어남"
- 이벤트 단위 채점: 이상 종류별로 잡았나, 시작 후 몇 분 만에 잡았나, 오탐 몇 건

준비: conda activate ai-basic
실행: python 90-extra/05-anomaly-aiops/01_threshold_vs_zscore.py
결과 그림: 90-extra/05-anomaly-aiops/out/01_threshold_vs_zscore.png
"""

from __future__ import annotations

import pandas as pd

from common import OUT, evaluate, load_metrics, print_header, setup_plot

WINDOW = 12      # 1시간 = 5분 × 12
Z_LIMIT = 4.0

df = load_metrics()
lat = df["latency_p95_ms"]
print(f"지표 {len(df):,}포인트 (5분 단위, {df['ts'].min():%m-%d} ~ {df['ts'].max():%m-%d})")
print("  정상 p95 지연 범위:", f"{lat[df.is_anomaly == 0].min():.0f} ~ {lat[df.is_anomaly == 0].max():.0f} ms",
      "  ← 평일 점심이 가장 높고 새벽이 가장 낮다 (하루 주기 = 계절성)\n")

# ── 1. 고정 임계값 ───────────────────────────────────────────────────────────
alarm_3000 = lat > 3000
alarm_2500 = lat > 2500

# ── 2. 롤링 z-score ─────────────────────────────────────────────────────────
# shift(1): 기준(평균·표준편차)은 "지금 값 직전 1시간" 으로만 만든다. 지금 값이 기준에 섞이면 자기 자신을 희석한다.
mean_1h = lat.rolling(WINDOW).mean().shift(1)
std_1h = lat.rolling(WINDOW).std().shift(1)
z = (lat - mean_1h) / std_1h
alarm_z = z > Z_LIMIT  # 지연은 "올라갈 때" 만 문제 → 한쪽 방향만

print("채점 (둘째 주부터, 칸 = 이상 시작 후 첫 알람까지 걸린 시간)")
print_header()
results = [
    evaluate(df, alarm_3000, "고정 임계값 > 3000ms"),
    evaluate(df, alarm_2500, "고정 임계값 > 2500ms"),
    evaluate(df, alarm_z, f"롤링 z > {Z_LIMIT:.0f} (창 1시간)"),
]
print("""
그래서 뭘 봐야 하나
- 3000ms: 오탐은 거의 없지만 night(새벽인데 낮만큼 바쁨)·stuck(GPU 멈춤)을 못 보고, drift 는 하루 넘게 지나서야 잡는다.
- 2500ms: 더 잡으려고 낮추면 오탐 건수가 확 뛴다 → 담당자가 알람을 무시하기 시작한다 (알람 피로).
- 롤링 z: spike 와 night 의 '시작 순간' 은 바로 잡지만 drift 는 못 본다. 기준(최근 1시간)도 같이 올라가기 때문.
- stuck 은 셋 다 못 잡는다. 지연은 정상이고 GPU 가 0 인 이상이라 '지연만 보는 알람' 으로는 원래 안 보인다 → 03 장.
""")

# 이벤트별로 실제 값이 어땠는지 (왜 놓쳤는지 숫자로 확인)
print("이상 구간별 p95 지연 (최대) 과 그때의 z 최대값")
for kind in ["spike", "stuck", "drift", "night"]:
    w = df["anomaly_kind"] == kind
    print(f"  {kind:<6} 지연 최대 {lat[w].max():>6.0f}ms   z 최대 {z[w].max():>6.1f}   "
          f"구간 {df.loc[w, 'ts'].min():%m-%d %H:%M} ~ {df.loc[w, 'ts'].max():%m-%d %H:%M}")
print("  → drift 는 지연이 3,700ms 넘게 올라도 z 는 낮다: 1시간 창 안에서는 '평소' 처럼 보인다.\n")

# ── 3. 그림 ─────────────────────────────────────────────────────────────────
plt = setup_plot()
fig, axes = plt.subplots(3, 1, figsize=(13, 10))

ax = axes[0]
ax.plot(df["ts"], lat, lw=0.5, color="#888", label="p95 지연")
ax.axhline(3000, color="red", ls="--", lw=1, label="고정 임계값 3000")
ax.axhline(2500, color="orange", ls=":", lw=1, label="고정 임계값 2500")
an = df["is_anomaly"] == 1
ax.scatter(df.loc[an, "ts"], lat[an], s=3, color="purple", label="정답 이상")
ax.set_title("28일 p95 지연과 고정 임계값")
ax.legend(loc="upper left", fontsize=8)

for ax, kind, pad in [(axes[1], "night", 6), (axes[2], "drift", 24)]:
    w = df["anomaly_kind"] == kind
    t0 = df.loc[w, "ts"].min() - pd.Timedelta(hours=pad)
    t1 = df.loc[w, "ts"].max() + pd.Timedelta(hours=pad)
    v = (df["ts"] >= t0) & (df["ts"] <= t1)
    ax.plot(df.loc[v, "ts"], lat[v], lw=0.8, color="#555", label="p95 지연")
    ax.plot(df.loc[v, "ts"], mean_1h[v], lw=1, color="steelblue", label="최근 1시간 평균 (z 의 기준)")
    ax.axhline(3000, color="red", ls="--", lw=1)
    hit = v & alarm_z
    ax.scatter(df.loc[hit, "ts"], lat[hit], color="red", s=20, zorder=3, label=f"z>{Z_LIMIT:.0f} 알람")
    ax.axvspan(df.loc[w, "ts"].min(), df.loc[w, "ts"].max(), color="purple", alpha=0.1, label=f"정답 {kind}")
    ax.set_title(f"{kind}: 롤링 z 가 {'시작만 잡는' if kind == 'night' else '못 잡는'} 이유 - 기준선이 따라 올라간다")
    ax.legend(loc="upper left", fontsize=8)

fig.tight_layout()
path = OUT / "01_threshold_vs_zscore.png"
fig.savefig(path, dpi=110)
print(f"그림 저장: {path.relative_to(OUT.parent.parent.parent)}")
