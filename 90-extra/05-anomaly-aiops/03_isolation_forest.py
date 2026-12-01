"""
03. IsolationForest: 지표 여러 개의 '조합' 이 이상한 것을 찾는다 (다변량 이상 탐지)

배우는 것
- 단변량(지표 하나씩) 규칙은 "GPU 0% 인데 지연은 평소대로" 같은 조합 이상을 사람이 규칙으로 다 써 줘야 한다.
- IsolationForest(격리 숲): 데이터를 무작위로 잘라 나가며 "몇 번 만에 혼자 떨어지나" 를 센다.
  이상한 점은 몇 번 안 잘라도 혼자 남는다 → 짧은 경로 = 이상 점수 높음. 정답 라벨 없이 정상 데이터만으로 학습한다.
- 특성(feature): gpu_util, latency, 시각(sin/cos, 23시와 0시가 가깝게), 주말 여부
  시각을 sin/cos 로 넣는 이유: 숫자 23 과 0 은 멀지만 실제 시간은 5분 차이다. 원 위의 좌표로 바꾸면 가까워진다.
- 임계값: 학습 기간(정상) 점수의 하위 0.2% → "정상 기간이라면 500번에 1번 울릴 정도"
- 비교: 지연+시각만 넣은 모델 vs GPU 까지 넣은 모델 → stuck 을 잡는지

준비: conda activate ai-basic
실행: python 90-extra/05-anomaly-aiops/03_isolation_forest.py
결과 그림: 90-extra/05-anomaly-aiops/out/03_isolation_forest.png
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from common import EVAL_START, OUT, evaluate, load_metrics, min_duration, print_header, setup_plot

df = load_metrics()
hour = df["ts"].dt.hour + df["ts"].dt.minute / 60
df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
df["weekend"] = (df["ts"].dt.day_of_week >= 5).astype(int)

train_mask = df["ts"] < pd.Timestamp(EVAL_START)   # 첫 주 = 정상만 있는 기간 (정답 라벨은 안 씀)
QUANTILE = 0.002

FEATURE_SETS = {
    "IForest (지연+시각)": ["latency_p95_ms", "hour_sin", "hour_cos", "weekend"],
    "IForest (GPU+지연+시각)": ["gpu_util", "latency_p95_ms", "hour_sin", "hour_cos", "weekend"],
}

print(f"학습: 첫 주 {train_mask.sum():,}포인트 (정상)  →  채점: 둘째 주부터 {(~train_mask).sum():,}포인트\n")
print_header()
scores = {}
for name, cols in FEATURE_SETS.items():
    started = time.perf_counter()
    model = IsolationForest(n_estimators=200, random_state=42)  # 학습 = 빌드. 정상 데이터로 '평소 모양' 을 익힌다
    model.fit(df.loc[train_mask, cols])
    s = pd.Series(model.score_samples(df[cols]), index=df.index)   # 낮을수록 이상 (경로가 짧다)
    limit = s[train_mask].quantile(QUANTILE)
    alarm = s < limit
    scores[name] = (s, limit, alarm)
    evaluate(df, alarm, name)
    evaluate(df, min_duration(alarm, 3), "  + 15분 연속 규칙")
    print(f"{'':<28}(학습+채점 {time.perf_counter() - started:.1f}초, 임계 점수 {limit:.3f})")

print("""
그래서 뭘 봐야 하나
- 지연+시각만 넣으면 stuck 을 놓친다 (지연이 정상이니까). GPU 를 넣으면 'GPU 0% 인데 낮 시간' 조합이 튀어서 잡힌다.
- 그런데 spike(지연 8,600ms)를 놓친다! IsolationForest 는 학습 범위 안에서만 자른다. 학습 때 최대 지연이 2,700ms 면
  8,600ms 도 '2,700ms 근처 끝값' 과 같은 칸에 들어가 점수가 비슷해진다 → 학습 기간의 가장 바쁜 점심과 구별이 안 된다.
  교훈: 모델 하나로 다 하지 말고 '고정 임계값(큰 폭증) + 계절성(시간대) + 다변량(조합)' 을 겹쳐 쓴다.
- 재현율이 낮은 건 drift 초반(아직 조금밖에 안 오른 구간)과 이상 구간 끝부분을 못 잡아서다.
  운영에선 '포인트를 다 맞히기' 보다 '이벤트마다 빨리 한 번 울리기' 가 중요하다 → 이벤트 단위 표를 먼저 본다.
""")

# spike 를 왜 놓쳤나: 점수 비교
s_all = scores["IForest (GPU+지연+시각)"][0]
spike = df["anomaly_kind"] == "spike"
print("spike 를 놓친 이유 (GPU+지연+시각 모델의 점수, 낮을수록 이상)")
print(f"  spike 구간 점수 최저 {s_all[spike].min():.3f}  (지연 {df.loc[spike, 'latency_p95_ms'].max():.0f}ms)")
print(f"  학습 기간 점수 최저 {s_all[train_mask].min():.3f}  (학습 기간 지연 최대 {df.loc[train_mask, 'latency_p95_ms'].max():.0f}ms)")
print(f"  임계 점수          {scores['IForest (GPU+지연+시각)'][1]:.3f}  → spike 가 임계보다 '덜 이상' 하게 나온다\n")

# spike + IForest 조합
combo = scores["IForest (GPU+지연+시각)"][2] | (df["latency_p95_ms"] > 3000)
print_header()
evaluate(df, min_duration(combo, 3), "IForest OR 지연>3000, 15분")
print("  → 두 규칙을 OR 로 겹치면 네 종류를 다 잡는다.\n")

# stuck 구간의 실제 값: 단일 지표로는 왜 안 보이나
w = df["anomaly_kind"] == "stuck"
night = (hour < 5) & (df["is_anomaly"] == 0)
print("stuck 구간 vs 평소 새벽")
print(f"  stuck   GPU {df.loc[w, 'gpu_util'].mean():5.1f}%  지연 {df.loc[w, 'latency_p95_ms'].mean():6.0f}ms  (평일 13~15시)")
print(f"  평소 새벽 GPU {df.loc[night, 'gpu_util'].mean():5.1f}%  지연 {df.loc[night, 'latency_p95_ms'].mean():6.0f}ms")
print("  → GPU 가 낮은 것도, 지연 2,300ms 도 각각은 '어디선가 본 값'. 낮 시간 + GPU 0 + 지연 정상의 '조합' 이 처음 보는 것.\n")

# ── 그림: GPU vs 지연 산점도 (정상 / 이상 종류별) ──────────────────────────────
plt = setup_plot()
s, limit, alarm = scores["IForest (GPU+지연+시각)"]
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
ax = axes[0]
normal = df["is_anomaly"] == 0
ax.scatter(df.loc[normal, "gpu_util"], df.loc[normal, "latency_p95_ms"], s=2, color="#bbb", label="정상")
for kind, color in zip(["spike", "stuck", "drift", "night"], ["red", "blue", "orange", "purple"]):
    k = df["anomaly_kind"] == kind
    ax.scatter(df.loc[k, "gpu_util"], df.loc[k, "latency_p95_ms"], s=8, color=color, label=kind)
ax.set_xlabel("GPU 사용률 (%)")
ax.set_ylabel("p95 지연 (ms)")
ax.set_title("GPU vs 지연: stuck 은 지연 축으로는 정상 범위 안")
ax.legend(fontsize=8, loc="upper right")
ax = axes[1]
ax.plot(df["ts"], s, lw=0.4, color="#666", label="이상 점수 (낮을수록 이상)")
ax.axhline(limit, color="red", ls="--", lw=1, label=f"임계 (학습 하위 {QUANTILE:.1%})")
an = df["is_anomaly"] == 1
ax.scatter(df.loc[an, "ts"], s[an], s=3, color="purple", label="정답 이상")
ax.set_title("IsolationForest 점수 (28일)")
ax.legend(fontsize=8, loc="lower left")
fig.tight_layout()
path = OUT / "03_isolation_forest.png"
fig.savefig(path, dpi=110)
print(f"그림 저장: {path.relative_to(OUT.parent.parent.parent)}")
