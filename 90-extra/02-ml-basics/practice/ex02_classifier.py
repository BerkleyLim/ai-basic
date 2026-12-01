"""
실습 02: 고객 문의 분류기 만들기 (분리 → 학습 → 리포트)

할 일: TODO 를 채워서 TF-IDF + 로지스틱 회귀 분류기를 만들고 classification_report 를 출력한다.
막히면: ../02_classification.py 참고 (정답 코드)
실행: python 90-extra/02-ml-basics/practice/ex02_classifier.py
"""

import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

sys.path.append(str(Path(__file__).resolve().parents[2]))  # 90-extra/sample_data.py
from sample_data import CATEGORIES, make_tickets  # noqa: E402

df = make_tickets()

# TODO 1: 학습 75% / 테스트 25% 로 나누기. 카테고리 비율이 양쪽에 같도록 stratify, random_state=42
#   힌트: train_test_split(df, test_size=0.25, stratify=df["category"], random_state=42)
train, test = None, None

if train is None:
    print("TODO 1 을 채우세요. (정답: 90-extra/02-ml-basics/02_classification.py 의 1, 3번)")
    sys.exit(0)

# TODO 2: TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)) + LogisticRegression(max_iter=1000)
#         파이프라인을 만들고 train["text"], train["category"] 로 학습
clf = None

if clf is None:
    print("TODO 2 를 채우세요.")
    sys.exit(0)

pred = clf.predict(test["text"])
print(classification_report(test["category"], pred, labels=CATEGORIES, digits=3, zero_division=0))

# TODO 3: 헷갈리는 문장(test["ambiguous"] == 1)만 골라 정확도를 계산해 출력
#   힌트: mask = (test["ambiguous"] == 1).to_numpy();  (pred[mask] == test["category"].to_numpy()[mask]).mean()
amb_acc = None
print("TODO 3 을 채우세요." if amb_acc is None else f"헷갈리는 문장 정확도: {amb_acc:.3f}")

# 도전: ngram_range 를 (1, 2) 로, analyzer 를 "word" 로 바꾸면 점수가 어떻게 변하나? 왜 그럴까?
_ = (make_pipeline, TfidfVectorizer, LogisticRegression, train_test_split)  # TODO 에서 쓸 도구들
