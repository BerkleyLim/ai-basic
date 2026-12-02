"""
실습 02: 고객 문의 분류기 만들기 (분리 → 학습 → 리포트)
정답본. 먼저 ../ex02_classifier.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/02-ml-basics/practice/solutions/ex02_classifier.py)

할 일: TODO 를 채워서 TF-IDF + 로지스틱 회귀 분류기를 만들고 classification_report 를 출력한다.
막히면: 90-extra/02-ml-basics/02_classification.py 참고 (1·3·5번)
정답: 90-extra/02-ml-basics/practice/solutions/ex02_classifier.py
실행: python 90-extra/02-ml-basics/practice/ex02_classifier.py

예제와 같은 설정: make_tickets() 600건, test_size=0.25, stratify, random_state=42, char_wb (2,4) + LogisticRegression.
  → classification_report 와 헷갈리는 문장 정확도가 02_classification.py 3번·5번과 같아야 한다.

기대 결과 (정답본 실행 값)
  - 테스트 150건, 5개 카테고리 모두 precision/recall 1.000, accuracy 1.000  (예제 3번과 같음)
  - 헷갈리는 문장 정확도 1.000 (12건)  (예제 5번과 같음. 학습에도 같은 템플릿이 있어 '외워서' 맞힌 것)
"""

import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

EXTRA = next(p for p in Path(__file__).resolve().parents if p.name == "90-extra")
sys.path.append(str(EXTRA))  # 90-extra/sample_data.py
from sample_data import CATEGORIES, make_tickets  # noqa: E402

df = make_tickets()

# TODO 1: 학습 75% / 테스트 25% 로 나누기. 카테고리 비율이 양쪽에 같도록 stratify, random_state=42
#   힌트: train_test_split(df, test_size=0.25, stratify=df["category"], random_state=42)
train, test = train_test_split(df, test_size=0.25, stratify=df["category"], random_state=42)

if train is None:
    print("TODO 1 을 채우세요. (정답본: 90-extra/02-ml-basics/practice/solutions/ex02_classifier.py)")
    sys.exit(0)

# TODO 2: TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)) + LogisticRegression(max_iter=1000)
#         파이프라인을 만들고 train["text"], train["category"] 로 학습
clf = make_pipeline(
    TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)),
    LogisticRegression(max_iter=1000),
)
clf.fit(train["text"], train["category"])

if clf is None:
    print("TODO 2 를 채우세요.")
    sys.exit(0)

pred = clf.predict(test["text"])
print(classification_report(test["category"], pred, labels=CATEGORIES, digits=3, zero_division=0))

# TODO 3: 헷갈리는 문장(test["ambiguous"] == 1)만 골라 정확도를 계산해 출력
#   힌트: mask = (test["ambiguous"] == 1).to_numpy();  (pred[mask] == test["category"].to_numpy()[mask]).mean()
mask = (test["ambiguous"] == 1).to_numpy()
amb_acc = (pred[mask] == test["category"].to_numpy()[mask]).mean()
print("TODO 3 을 채우세요." if amb_acc is None else f"헷갈리는 문장 정확도: {amb_acc:.3f}")

# 도전: ngram_range 를 (1, 2) 로, analyzer 를 "word" 로 바꾸면 점수가 어떻게 변하나? 왜 그럴까?
_ = (make_pipeline, TfidfVectorizer, LogisticRegression, train_test_split)  # TODO 에서 쓸 도구들
