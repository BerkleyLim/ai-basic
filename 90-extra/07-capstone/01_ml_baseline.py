"""
01. 가벼운 ML 기준선: TF-IDF(글자 2~4개 조각) + 로지스틱 회귀로 문의 분류

배우는 것
- 기준선(baseline): 비싼 방법(LLM)을 쓰기 전에 "싸고 단순한 방법이 몇 점인지" 먼저 잰다. 비교의 출발점.
- TF-IDF char_wb(2~4): 문장을 글자 2~4개 조각으로 쪼개 숫자 벡터로 만든다. 한국어는 조사가 붙어서
  단어 단위보다 글자 조각이 잘 맞는다 ("환불해", "환불받" 모두 '환불' 조각을 가진다).
- 로지스틱 회귀: 조각마다 카테고리별 가중치를 배워 확률을 낸다. predict_proba 의 최댓값 = 모델의 '확신도'
  → 03 하이브리드에서 "확신이 낮은 것만 LLM 으로" 라우팅할 때 쓴다.
- 운영 숫자도 같이 잰다: 1건 추론 지연(ms), 모델 파일 크기(pickle = 빌드 산출물 jar), 학습 시간.
- 결과를 out/ml_results.json 에 저장 → 03 에서 LLM 결과와 비교.

준비: conda activate ai-basic
실행: python 90-extra/07-capstone/01_ml_baseline.py
"""

from __future__ import annotations

import pickle
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from common import CATEGORIES, ML_RESULTS, OUT, load_split, novel_frame, save_json, scores

train, test = load_split()
novel = novel_frame()
print(f"학습 {len(train)}건 / 테스트 {len(test)}건 (헷갈리는 문장 {test['ambiguous'].sum()}건) / 새 표현 {len(novel)}건")
print(f"테스트 카테고리 분포: {test['category'].value_counts().to_dict()}\n")

# ── 1. 학습 (= 빌드) ─────────────────────────────────────────────────────────
model = make_pipeline(
    TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)),
    LogisticRegression(max_iter=2000, C=10),
)
started = time.perf_counter()
model.fit(train["text"], train["category"])
train_sec = time.perf_counter() - started

# ── 2. 정확도 ───────────────────────────────────────────────────────────────
proba = model.predict_proba(test["text"])
pred = model.classes_[proba.argmax(axis=1)]
s = scores(test["category"].tolist(), pred.tolist())
amb = test["ambiguous"] == 1
amb_acc = float((pred[amb] == test.loc[amb, "category"]).mean())

novel_proba = model.predict_proba(novel["text"])
novel_pred = model.classes_[novel_proba.argmax(axis=1)]
novel_acc = float((novel_pred == novel["category"]).mean())

# ── 3. 운영 숫자: 1건씩 요청이 들어온다고 보고 지연 측정 ─────────────────────────
model.predict(test["text"].head(5).tolist())  # 워밍업 (첫 호출은 라이브러리 초기화로 느리다)
times = []
for text in test["text"]:
    t0 = time.perf_counter()
    model.predict([text])
    times.append((time.perf_counter() - t0) * 1000)
# 다른 프로세스가 CPU 를 쓰면 몇 건이 크게 튄다 → 평균보다 중앙값이 '보통 1건' 에 가깝다
model_bytes = len(pickle.dumps(model))
OUT.mkdir(exist_ok=True)
(OUT / "ml_model.pkl").write_bytes(pickle.dumps(model))

print("── ML 결과 ──")
print(f"정확도        {s['accuracy']:.3f}   ← 테스트 120건 중 맞힌 비율")
print(f"매크로 F1     {s['macro_f1']:.3f}   ← 작은 카테고리(교환·계정·기타)도 똑같이 중요하게 본 점수")
print(f"카테고리별 재현율 {s['recall_by_class']}   ← 어느 카테고리를 놓치는지")
print(f"헷갈리는 문장 정확도 {amb_acc:.3f} ({int(amb.sum())}건)")
print(f"새 표현 정확도      {novel_acc:.3f} ({len(novel)}건)   ← 학습 템플릿과 말투가 다른 문의. 진짜 실력은 여기서 드러난다")
print(f"1건 추론 지연  중앙값 {np.median(times):.2f}ms, p95 {np.percentile(times, 95):.2f}ms (CPU)")
print(f"모델 크기      {model_bytes / 1024:.0f} KB (pickle)   학습 시간 {train_sec:.2f}초")

print("\n새 표현에서 틀린 것 (확신도 = predict_proba 최댓값)")
for (_, row), p, pr in zip(novel.iterrows(), novel_pred, novel_proba.max(axis=1)):
    if p != row["category"]:
        print(f"  ✗ [{row['category']}→{p}] 확신도 {pr:.2f}  {row['text']}")
print("""
그래서 뭘 봐야 하나
- 테스트 정확도가 매우 높은 건 테스트 문장도 학습과 '같은 템플릿' 에서 나왔기 때문이다 (가상 데이터의 한계).
- 새 표현 정확도가 실제 운영에서 기대할 수 있는 값에 더 가깝다. 틀린 문장의 확신도가 낮다면 → 하이브리드 기회.
- 지연은 ms 단위, 모델은 수백 KB. GPU 가 필요 없다. 이것이 LLM 과 비교할 '기준선' 이다.
""")

save_json(ML_RESULTS, {
    "method": "TF-IDF(char_wb 2~4) + LogisticRegression",
    "summary": {
        **s,
        "ambiguous_accuracy": amb_acc,
        "novel_accuracy": novel_acc,
        "latency_ms_mean": float(np.median(times)),  # 03 비교표용 (중앙값)
        "latency_ms_p95": float(np.percentile(times, 95)),
        "model_kb": model_bytes / 1024,
        "train_sec": train_sec,
        "n_test": len(test),
    },
    "test": [
        {"ticket_id": int(r.ticket_id), "text": r.text, "label": r.category, "ambiguous": int(r.ambiguous),
         "pred": str(p), "confidence": round(float(c), 4)}
        for r, p, c in zip(test.itertuples(), pred, proba.max(axis=1))
    ],
    "novel": [
        {"ticket_id": r.ticket_id, "text": r.text, "label": r.category, "pred": str(p), "confidence": round(float(c), 4)}
        for r, p, c in zip(novel.itertuples(), novel_pred, novel_proba.max(axis=1))
    ],
})
print(f"저장: {ML_RESULTS.relative_to(OUT.parent.parent.parent)}  (+ 모델 파일 out/ml_model.pkl)")
assert set(model.classes_) <= set(CATEGORIES)
