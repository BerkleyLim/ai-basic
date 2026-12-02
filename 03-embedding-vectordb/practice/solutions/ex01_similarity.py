"""[정답] 실습 1: 임베딩 + 코사인 유사도 직접 계산

정답본: 이 파일
할 일: TODO 를 채워서 "질문과 가장 비슷한 FAQ 3개" 를 numpy 로 찾는다 (DB 없이).
막히면: ../02_similarity.py 참고, 정답본: solutions/ex01_similarity.py
준비: ollama pull bge-m3
실행: python 03-embedding-vectordb/practice/solutions/ex01_similarity.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # common.py, faq_data.py
from common import embed  # noqa: E402
from faq_data import FAQS  # noqa: E402

QUESTION = "물건 언제쯤 받을 수 있나요"


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# TODO 2: FAQ 의 content 전부를 한 번에 임베딩해서 numpy 배열로 (embed 는 리스트를 받는다)
faq_vecs = np.array(embed([f["content"] for f in FAQS]))

# TODO 3: QUESTION 을 임베딩 (embed([...])[0])
q_vec = np.array(embed([QUESTION])[0])

# TODO 4: 각 FAQ 와 질문의 유사도를 계산해서 리스트로
scores = [cosine(q_vec, v) for v in faq_vecs]

print(f"질문: {QUESTION}")
for idx in np.argsort(-np.array(scores))[:3]:
    print(f"  {scores[idx]:.3f}  {FAQS[idx]['title']}")


# 도전 1: cosine 대신 np.dot(q_vec, faq_vecs[i]) 만 써도 같은 값이 나오는 이유는? (01_embedding.py 의 norm)
# 도전 2: QUESTION 을 바꿔 가며, 무관한 FAQ 의 점수가 0 이 아니라 0.4~0.5 쯤 나오는 것 확인 → 점수 '기준선' 을 데이터로 정해야 하는 이유
