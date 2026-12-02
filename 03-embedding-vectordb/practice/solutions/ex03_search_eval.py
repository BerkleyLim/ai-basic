"""[정답] 실습 3: 검색 품질을 숫자로 — 나만의 테스트 질문 만들기 (작은 평가셋)

배경: "검색 잘 되나?" 를 감으로 보지 않고 **top1 / top3 적중률**로 본다. 모델·청크·프롬프트를 바꿀 때마다 다시 돌리는 회귀 테스트(06 단계)의 시작.
정답본: 질문 예시 (정답은 하나가 아니다)
할 일: TODO 를 채우고 실행 → 적중률을 확인하고, 틀린 질문은 왜 틀렸는지 생각해 본다.
먼저: python 03-embedding-vectordb/03_pgvector.py (FAQ 적재)
정답본: solutions/ex03_search_eval.py
실행: python 03-embedding-vectordb/practice/solutions/ex03_search_eval.py
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import DATABASE_URL, embed, to_pgvector  # noqa: E402

# 문서 id 는 03_pgvector.py 가 FAQ 순서대로 1~22 로 넣는다 (faq_data.py 의 id 와 같다)
# TODO 1: (질문, 기대 FAQ id) 를 5개 이상 직접 만들기. FAQ 와 **단어가 안 겹치게** 고객 말투로
#   예) ("계정이 잠겼어요 어떡해요", 12)
MY_QUESTIONS: list[tuple[str, int]] = [
    ("계정이 잠겼어요 어떡해요", 12),
    ("탈퇴는 어디서 하나요", 13),
    ("세금 처리용 증빙 뽑을 수 있어요?", 16),
    ("선물할 거라 예쁘게 싸 주세요", 20),
    ("신발이 작아서 한 치수 큰 걸로 바꾸고 싶어요", 10),
    ("배송비 얼마예요?", 1),  # 일부러 애매한 질문 (환불·교환 FAQ 에 배송비 언급이 흩어져 있음)
]

SQL = """
SELECT d.id FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s)
ORDER BY c.embedding <=> %(q)s::vector LIMIT 3
"""

with psycopg.connect(DATABASE_URL) as conn:
    top1 = top3 = 0
    for question, expected in MY_QUESTIONS:
        q = to_pgvector(embed([question])[0])
        ids = [r[0] for r in conn.execute(SQL, {"q": q, "roles": ["agent"]})]
        top1 += ids[:1] == [expected]
        top3 += expected in ids
        mark = "✅" if ids[:1] == [expected] else ("🔸" if expected in ids else "❌")
        print(f"{mark} {question:<28} 기대 {expected:>2} / 결과 {ids}")

    n = len(MY_QUESTIONS) or 1
    print(f"top1 {top1 / n:.0%}  top3 {top3 / n:.0%}  ({len(MY_QUESTIONS)}문항)")

# 도전 1: 일부러 애매한 질문("배송비 얼마예요?")을 넣어 보기 → 어떤 FAQ 들이 경쟁하나?
# 도전 2: FAQ 하나의 문장을 바꾸고(faq_data.py) 03_pgvector.py 로 재적재 → 적중률이 어떻게 변하나? (= 문서 품질이 검색 품질)
