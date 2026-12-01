"""
05 장 공통 도우미 (Spring 으로 치면 @Configuration + 유틸 클래스)

- 데이터 불러오기 (90-extra/sample_data.py)
- "몇 포인트 연속일 때만 알람" 규칙 (= Prometheus 알람 규칙의 `for: 15m`)
- 탐지 결과 채점: 이상 종류(kind) 별로 잡았나 / 몇 분 만에 잡았나 / 오탐 몇 번

직접 실행하지 않는다. 01~04 예제와 practice/ 가 import 해서 쓴다.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

CHAPTER = Path(__file__).resolve().parent
OUT = CHAPTER / "out"
sys.path.insert(0, str(CHAPTER.parent))  # 90-extra/ → sample_data import

from sample_data import make_metrics, make_request_log  # noqa: E402,F401

KINDS = ["spike", "stuck", "drift", "night"]
STEP_MIN = 5            # 지표 1포인트 = 5분
EVAL_START = "2026-11-09"  # 첫 주(11/02~11/08)는 "기준선 쌓는 기간" → 모든 방법을 둘째 주부터 같은 범위로 채점


def setup_plot():
    """matplotlib 를 화면 없이(Agg) 쓰고 한글 폰트를 맞춘다. 그림은 out/ 에 png 로 저장."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    try:
        plt.rcParams["font.family"] = "AppleGothic"
    except Exception:  # 폰트가 없으면 기본 폰트 (한글이 네모로 나올 수 있음)
        pass
    plt.rcParams["axes.unicode_minus"] = False
    OUT.mkdir(exist_ok=True)
    return plt


def load_metrics() -> pd.DataFrame:
    """5분 단위 GPU 사용률 · p95 지연 (28일). 정답 라벨 is_anomaly, anomaly_kind 포함."""
    return make_metrics()


def min_duration(alarm: pd.Series, points: int) -> pd.Series:
    """alarm 이 `points` 개 연속 True 일 때부터 True. (Prometheus `for: 15m` 과 같은 효과, 5분×3)

    예: points=3 → 3번째 연속 포인트에서 처음 알람이 울린다. 한두 포인트 튀는 잡음은 무시된다.
    """
    a = alarm.fillna(False).astype(int)
    return a.rolling(points, min_periods=points).sum().eq(points)


def _runs(flag: pd.Series) -> list[tuple[int, int]]:
    """True 가 연속된 구간들의 (시작 위치, 끝 위치) 목록. 알람 '건수' 를 세는 데 쓴다."""
    v = flag.to_numpy()
    runs, start = [], None
    for i, x in enumerate(v):
        if x and start is None:
            start = i
        elif not x and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(v) - 1))
    return runs


def evaluate(df: pd.DataFrame, alarm: pd.Series, name: str, verbose: bool = True) -> dict:
    """알람 결과를 정답 라벨과 비교해 채점한다. EVAL_START 이후만 본다.

    - 이벤트 단위: kind 마다 "구간 안에서 한 번이라도 울렸나" + "구간 시작 후 첫 알람까지 몇 분"
    - 오탐 건수: 정상 구간에서만 울린 알람 묶음(연속 구간) 수. 운영자가 새벽에 깨는 횟수다.
    - 포인트 단위: 정밀도(울린 것 중 진짜 이상 비율), 재현율(진짜 이상 중 울린 비율) → 02 장 지표
    """
    mask = df["ts"] >= pd.Timestamp(EVAL_START)
    d = df[mask].reset_index(drop=True)
    a = alarm[mask].fillna(False).astype(bool).reset_index(drop=True)

    result = {"name": name, "events": {}}
    for kind in KINDS:
        w = d["anomaly_kind"] == kind
        hit = a & w
        if hit.any():
            first = d.loc[hit.idxmax(), "ts"]
            delay = (first - d.loc[w.idxmax(), "ts"]).total_seconds() / 60
            result["events"][kind] = round(delay)
        else:
            result["events"][kind] = None

    false_runs = [r for r in _runs(a) if d["is_anomaly"].iloc[r[0]: r[1] + 1].sum() == 0]
    tp = int((a & (d["is_anomaly"] == 1)).sum())
    fp = int((a & (d["is_anomaly"] == 0)).sum())
    fn = int((~a & (d["is_anomaly"] == 1)).sum())
    result.update(
        false_alarms=len(false_runs),
        precision=tp / (tp + fp) if tp + fp else 0.0,
        recall=tp / (tp + fn) if tp + fn else 0.0,
    )
    if verbose:
        print_row(result)
    return result


def fmt_delay(minutes: int | None) -> str:
    if minutes is None:
        return "놓침 ✗"
    if minutes >= 120:
        return f"{minutes / 60:.0f}시간 후"
    return f"{minutes}분 후"


def print_header() -> None:
    print(f"{'방법':<28}" + "".join(f"{k:>12}" for k in KINDS) + f"{'오탐(건)':>10}{'정밀도':>8}{'재현율':>8}")
    print("-" * 110)


def print_row(r: dict) -> None:
    cells = "".join(f"{fmt_delay(r['events'][k]):>12}" for k in KINDS)
    print(f"{r['name']:<28}{cells}{r['false_alarms']:>10}{r['precision']:>9.2f}{r['recall']:>9.2f}")


def seasonal_baseline(values: pd.Series, ts: pd.Series, history_days: int = 8, pool: int = 1):
    """같은 요일유형(평일/주말) · 같은 시각의 '과거' 값으로 기준선(중앙값)과 퍼짐(MAD)을 만든다.

    - 오늘 값은 기준선에 안 쓴다 (미래 정보 누출 방지, 실시간 알람과 같은 조건).
    - pool=1 이면 앞뒤 1칸(±5분)도 같이 써서 표본을 3배로 늘린다.
    - 값이 비어 있는(NaN) 칸은 빼고 계산한다.
    - 중앙값·MAD 는 평균·표준편차보다 '과거의 이상치' 에 덜 흔들린다 (robust 통계).

    반환: (median, scale) 두 Series. scale = 1.4826 × MAD (정규분포면 표준편차와 같아지는 보정값)
    """
    s = pd.Series(values.to_numpy(), index=pd.DatetimeIndex(ts))
    per_day = 24 * 60 // STEP_MIN
    days = pd.DatetimeIndex(s.index.normalize().unique())
    M = s.to_numpy()[: len(days) * per_day].reshape(len(days), per_day)  # 행=날짜, 열=하루 중 칸(288개)
    weekend = days.day_of_week >= 5

    med = np.full_like(M, np.nan, dtype=float)
    scale = np.full_like(M, np.nan, dtype=float)
    for d in range(len(days)):
        hist = [p for p in range(d) if weekend[p] == weekend[d]][-history_days:]
        if len(hist) < 2:  # 과거가 너무 적으면 기준선을 만들지 않는다 (알람도 안 울림)
            continue
        H = M[hist]
        pooled = np.vstack([np.roll(H, k, axis=1) for k in range(-pool, pool + 1)])
        with warnings.catch_warnings():  # 값이 전부 비어 있는 칸(NaN)은 기준선도 NaN 으로 둔다
            warnings.simplefilter("ignore", RuntimeWarning)
            m = np.nanmedian(pooled, axis=0)
            mad = np.nanmedian(np.abs(pooled - m), axis=0)
        med[d], scale[d] = m, 1.4826 * mad
    return pd.Series(med.ravel(), index=values.index), pd.Series(scale.ravel(), index=values.index)
