"""
02. 코사인 유사도 직접 계산 — "의미가 비슷하다" 를 숫자로 확인

배우는 것
- 코사인 유사도 = 두 벡터가 같은 방향을 가리키는 정도. 1 에 가까울수록 비슷, 0 근처면 무관.
- 정규화된 벡터(길이 1)끼리는 **코사인 유사도 = 내적(dot)**. 그래서 DB 도 빠르게 계산한다.
- 키워드 검색(단어가 겹치나) vs 의미 검색(뜻이 같나) 차이를 같은 문장으로 비교.

실행: python 03-embedding-vectordb/02_similarity.py
"""

import numpy as np

from common import embed
from faq_data import FAQS


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """cos θ = (a·b) / (|a| |b|)"""
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def keyword_overlap(a: str, b: str) -> int:
    """키워드 검색 흉내: 띄어쓰기 단위로 겹치는 단어 수 (LIKE '%단어%' 와 비슷한 감각)"""
    return len(set(a.split()) & set(b.split()))


# 1. 문장 쌍 비교
pairs = [
    ("환불은 언제까지 되나요?", "돈 돌려받으려면 며칠 안에 말해야 돼요?"),   # 뜻 같음, 단어 다름
    ("환불은 언제까지 되나요?", "배송은 언제까지 오나요?"),                 # 단어 비슷, 뜻 다름
    ("환불은 언제까지 되나요?", "로그인이 계속 막혀요"),                    # 무관
]
vecs = np.array(embed([s for pair in pairs for s in pair]))
print("== 문장 쌍 ==")
for i, (a, b) in enumerate(pairs):
    sim = cosine(vecs[2 * i], vecs[2 * i + 1])
    print(f"{sim:.3f}  겹치는 단어 {keyword_overlap(a, b)}개  | {a}  ↔  {b}")

# 2. 질문 하나를 FAQ 전체와 비교해서 순위 매기기 (= 벡터 DB 가 하는 일을 numpy 로)
question = "상자 열어보니 깨져 있었어요"
faq_vecs = np.array(embed([f["content"] for f in FAQS]))
q_vec = np.array(embed([question])[0])

scores = faq_vecs @ q_vec  # 정규화된 벡터라 내적 = 코사인 유사도 (행렬 곱 한 번으로 전부)
top = np.argsort(-scores)[:3]
print(f"\n== '{question}' 와 가까운 FAQ Top 3 ==")
for rank, idx in enumerate(top, 1):
    print(f"{rank}. {scores[idx]:.3f}  [{FAQS[idx]['title']}] {FAQS[idx]['content'][:40]}...")

# 3. 코사인 유사도 = 내적 확인
print(f"\ncosine={cosine(q_vec, faq_vecs[top[0]]):.6f}  dot={float(q_vec @ faq_vecs[top[0]]):.6f}  (같으면 정규화된 벡터)")
