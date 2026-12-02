"""
실습 03: 임계값별 정밀도 / 재현율 직접 계산하기
정답본. 먼저 ../ex03_threshold.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/02-ml-basics/practice/solutions/ex03_threshold.py)

할 일: sklearn 지표 함수를 쓰지 않고 TP/FP/FN 을 직접 세서 정밀도·재현율을 계산한다.
막히면: 90-extra/02-ml-basics/04_metrics.py 의 2번 참고 (예제는 sklearn 함수로 같은 값을 낸다)
정답: 90-extra/02-ml-basics/practice/solutions/ex03_threshold.py
실행: python 90-extra/02-ml-basics/practice/ex03_threshold.py

예제와 같은 설정: make_tickets(n=1200, ambiguous_ratio=0.3), test_size=0.3, stratify, random_state=7,
  글자 조각 30개(max_features=30) + LogisticRegression(C=0.3). 예제 2번 표는 임계값 0.3/0.5/0.7 만,
  실습은 0.2~0.8 을 본다 → 0.3/0.5/0.7 행의 정밀도·재현율이 예제와 같아야 한다.

기대 결과 (정답본 실행 값, 테스트 360건 중 환불 128건)
  - 임계값 0.3: TP 125 / FP 84 / FN 3  → 정밀도 0.598, 재현율 0.977  (예제 2번과 같음)
  - 임계값 0.5: TP  93 / FP 25 / FN 35 → 정밀도 0.788, 재현율 0.727  (예제 2번과 같음)
  - 임계값 0.7: TP  38 / FP  0 / FN 90 → 정밀도 1.000, 재현율 0.297  (예제 2번과 같음)
"""

import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

EXTRA = next(p for p in Path(__file__).resolve().parents if p.name == "90-extra")
sys.path.append(str(EXTRA))  # 90-extra/sample_data.py
from sample_data import make_tickets  # noqa: E402

tickets = make_tickets(n=1200, ambiguous_ratio=0.3)   # 04_metrics.py 2번과 같은 설정
tickets["is_refund"] = (tickets["category"] == "환불").astype(int)
train, test = train_test_split(tickets, test_size=0.3, stratify=tickets["is_refund"], random_state=7)
clf = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), max_features=30),
                    LogisticRegression(max_iter=1000, C=0.3))
clf.fit(train["text"], train["is_refund"])
proba = clf.predict_proba(test["text"])[:, 1]      # 환불일 확률
y = test["is_refund"].to_numpy()                   # 정답 (1 = 환불)

print(" 임계값 |  TP |  FP |  FN | 정밀도 | 재현율")
for th in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]:
    pred = (proba >= th).astype(int)

    # TODO 1: TP(맞게 환불이라 함), FP(환불 아닌데 환불이라 함), FN(환불인데 놓침) 세기
    #   힌트: tp = int(((pred == 1) & (y == 1)).sum())
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())

    if tp is None:
        print("TODO 1 을 채우세요. (정답본: 90-extra/02-ml-basics/practice/solutions/ex03_threshold.py)")
        sys.exit(0)

    # TODO 2: 정밀도 = TP / (TP + FP),  재현율 = TP / (TP + FN)   (분모가 0 이면 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    if precision is None:
        print("TODO 2 를 채우세요.")
        sys.exit(0)

    print(f"  {th:.1f}  | {tp:3d} | {fp:3d} | {fn:3d} |  {precision:.3f} |  {recall:.3f}")

# TODO 3 (생각): "환불 문의를 상담원 긴급 큐로 보내기" 와 "자동 환불 실행" 에 각각 어떤 임계값을 고르겠나?
#   답을 아래 print 에 적어 보자.
print("\n내 선택: 긴급 큐 = 0.3, 자동 환불 = 0.6 이상  (이유: 긴급 큐는 놓치면 안 되니 재현율 0.977(3건만 놓침), 자동 환불은 잘못 실행하면 안 되니 정밀도 1.000. 나머지는 사람에게)")
