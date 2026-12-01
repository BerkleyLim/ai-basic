"""
실습 03: 임계값별 정밀도 / 재현율 직접 계산하기

할 일: sklearn 지표 함수를 쓰지 않고 TP/FP/FN 을 직접 세서 정밀도·재현율을 계산한다.
막히면: ../04_metrics.py 의 2번 참고 (정답 코드는 sklearn 함수로 같은 값을 낸다)
실행: python 90-extra/02-ml-basics/practice/ex03_threshold.py
"""

import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

sys.path.append(str(Path(__file__).resolve().parents[2]))  # 90-extra/sample_data.py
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
    tp, fp, fn = None, None, None

    if tp is None:
        print("TODO 1 을 채우세요. (정답: 90-extra/02-ml-basics/04_metrics.py 의 2번)")
        sys.exit(0)

    # TODO 2: 정밀도 = TP / (TP + FP),  재현율 = TP / (TP + FN)   (분모가 0 이면 0)
    precision, recall = None, None

    if precision is None:
        print("TODO 2 를 채우세요.")
        sys.exit(0)

    print(f"  {th:.1f}  | {tp:3d} | {fp:3d} | {fn:3d} |  {precision:.3f} |  {recall:.3f}")

# TODO 3 (생각): "환불 문의를 상담원 긴급 큐로 보내기" 와 "자동 환불 실행" 에 각각 어떤 임계값을 고르겠나?
#   답을 아래 print 에 적어 보자.
print("\n내 선택: 긴급 큐 = ?, 자동 환불 = ?  (이유: TODO)")
