"""
04. 지표의 함정: 불균형 데이터, 정밀도 vs 재현율, 임계값, 앙상블 비교

배우는 것
- "전부 다수 클래스로 찍는" 더미 모델이 정확도 99% 가 나오는 함정
- 이진 분류 "환불 문의인가?" 에서 임계값(0.3/0.5/0.7)에 따른 정밀도·재현율 변화
- 언제 재현율이 중요하고(놓치면 안 됨), 언제 정밀도가 중요한가(잘못 실행하면 안 됨)
- 표 데이터에서 로지스틱 회귀 vs 랜덤포레스트 vs 그래디언트 부스팅 간단 비교

준비: conda activate ai-basic
실행: python 90-extra/02-ml-basics/04_metrics.py
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from sample_data import make_metrics, make_request_log, make_tickets  # noqa: E402

pd.set_option("display.width", 120)


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def report(name: str, y_true, y_pred) -> dict:
    return {
        "모델": name,
        "정확도": round(accuracy_score(y_true, y_pred), 3),
        "정밀도": round(precision_score(y_true, y_pred, zero_division=0), 3),
        "재현율": round(recall_score(y_true, y_pred, zero_division=0), 3),
        "F1": round(f1_score(y_true, y_pred, zero_division=0), 3),
    }


# ── 1. 불균형 데이터 함정 ──────────────────────────────────────────────────
title("1. 함정: '에러 없음' 으로만 찍어도 정확도 99%")
log = make_request_log()
y = (log["status"] >= 500).astype(int).to_numpy()   # 1 = 5xx 에러 요청
print(f"전체 {len(y):,}건 중 5xx {y.sum()}건 ({y.mean() * 100:.2f}%) → 심한 불균형")
dummy = DummyClassifier(strategy="most_frequent").fit(np.zeros((len(y), 1)), y)
print(pd.DataFrame([report("더미(항상 정상)", y, dummy.predict(np.zeros((len(y), 1))))]).to_string(index=False))
print("→ 정확도 99% 인데 에러를 하나도 못 잡는다(재현율 0). 이런 알람 모델은 쓸모가 없다")
print("→ 불균형 문제는 정확도 대신 '소수 클래스의 정밀도·재현율·F1' 을 본다")

# ── 2. 임계값과 정밀도 · 재현율 ────────────────────────────────────────────
title("2. '환불 문의인가?' 이진 분류: 임계값에 따른 변화")
# 실제 문의처럼 어렵게: 헷갈리는 문장 30% ("환불 대신 교환", "배송 늦어서 환불" ...),
# 모델도 가볍게: 글자 조각 30개만 쓰는 작은 모델. (02 예제처럼 쉬우면 확률이 0/1 로 몰려 임계값 효과가 안 보인다)
tickets = make_tickets(n=1200, ambiguous_ratio=0.3)
tickets["is_refund"] = (tickets["category"] == "환불").astype(int)
train, test = train_test_split(tickets, test_size=0.3, stratify=tickets["is_refund"], random_state=7)
clf = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), max_features=30),
                    LogisticRegression(max_iter=1000, C=0.3))
clf.fit(train["text"], train["is_refund"])
proba = clf.predict_proba(test["text"])[:, 1]   # "환불일 확률" (0~1)
print(f"테스트 {len(test)}건 중 환불 {test['is_refund'].sum()}건 (헷갈리는 문장 30% 섞인 어려운 버전)")

rows = []
for th in [0.3, 0.5, 0.7]:
    pred = (proba >= th).astype(int)
    r = report(f"임계값 {th}", test["is_refund"], pred)
    r["환불로 판정"] = int(pred.sum())
    r["놓친 환불"] = int(((pred == 0) & (test["is_refund"] == 1)).sum())
    r["잘못 판정"] = int(((pred == 1) & (test["is_refund"] == 0)).sum())
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))
print("→ 임계값을 낮추면 '조금만 의심돼도 환불' → 재현율↑(덜 놓침), 정밀도↓(엉뚱한 것도 섞임)")
print("→ 임계값을 높이면 반대. 모델을 다시 학습하지 않아도 이 숫자 하나로 성격을 바꾼다 (운영 설정값)")
print()
print("  재현율이 중요할 때: 긴급 문의 라우팅, 장애 알람 → 놓치면 큰일. 오탐 몇 개는 사람이 걸러낸다 → 임계값 낮게")
print("  정밀도가 중요할 때: 자동 환불 실행, 자동 계정 잠금 → 잘못 실행하면 돈·신뢰 손실 → 임계값 높게 + 나머지는 사람에게")

# ── 3. 표 데이터: 선형 vs 트리 앙상블 ──────────────────────────────────────
title("3. 표 데이터: 로지스틱 회귀 vs 랜덤포레스트 vs 그래디언트 부스팅")
m = make_metrics()
m["hour"] = m["ts"].dt.hour
m["weekend"] = (m["ts"].dt.day_of_week >= 5).astype(int)
X = m[["gpu_util", "latency_p95_ms", "hour", "weekend"]].to_numpy()
y = m["is_anomaly"].to_numpy()
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, stratify=y, random_state=0)
print(f"5분 단위 지표 {len(m):,}행, 이상 비율 {y.mean() * 100:.1f}%. 특징: GPU 사용률, p95 지연, 시각, 주말 여부")
print("(무작위 분리라 이웃 시점이 학습에 섞여 실제보다 쉽다. 제대로 된 시계열 평가는 05 장)")

models = {
    "로지스틱 회귀": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
    "랜덤포레스트": RandomForestClassifier(n_estimators=200, random_state=0, n_jobs=-1),
    "그래디언트 부스팅": HistGradientBoostingClassifier(random_state=0),
}
rows = []
for name, model in models.items():
    t0 = time.perf_counter()
    model.fit(X_tr, y_tr)
    sec = time.perf_counter() - t0
    r = report(name, y_te, model.predict(X_te))
    r["학습(초)"] = round(sec, 2)
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))
print("→ 로지스틱 회귀는 '직선 하나' 로 나누므로 '새벽인데 GPU 85%' 같은 조합(시각 × 사용률)을 못 잡는다")
print("→ 트리 앙상블은 '시각<6 이고 GPU>60 이면 이상' 같은 규칙 조합을 스스로 찾는다")
print("→ 실무 감각: 표 데이터는 딥러닝보다 그래디언트 부스팅(XGBoost/LightGBM 류)을 먼저 써 본다. 빠르고 튜닝이 적다")
