"""실습 3: 검색 품질을 숫자로 — 나만의 테스트 질문 만들기 (작은 평가셋)

배경: "검색 잘 되나?" 를 감으로 보지 않고 **top1 / top3 적중률**로 본다. 모델·청크·프롬프트를 바꿀 때마다 다시 돌리는 회귀 테스트(06 단계)의 시작.
할 일: TODO 를 채우고 실행 → 적중률을 확인하고, 틀린 질문은 왜 틀렸는지 생각해 본다.
먼저: python 03-embedding-vectordb/03_pgvector.py (FAQ 적재)
정답본: solutions/ex03_search_eval.py
실행: python 03-embedding-vectordb/practice/ex03_search_eval.py
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATABASE_URL, embed, to_pgvector  # noqa: E402

# 문서 id 는 03_pgvector.py 가 FAQ 순서대로 1~22 로 넣는다 (faq_data.py 의 id 와 같다)
# TODO 1: (질문, 기대 FAQ id) 를 5개 이상 직접 만들기. FAQ 와 **단어가 안 겹치게** 고객 말투로
#   예) ("계정이 잠겼어요 어떡해요", 12)
MY_QUESTIONS: list[tuple[str, int]] = []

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
        # TODO 2: 1등이 expected 면 top1 += 1, 3개 안에 있으면 top3 += 1
        # TODO 3: 질문, 기대 id, 결과 ids 를 한 줄로 출력 (맞으면 ✅, 3등 안이면 🔸, 아니면 ❌)

    n = len(MY_QUESTIONS) or 1
    # TODO 4: top1 적중률, top3 적중률을 % 로 출력

# 도전 1: 일부러 애매한 질문("배송비 얼마예요?")을 넣어 보기 → 어떤 FAQ 들이 경쟁하나?
# 도전 2: FAQ 하나의 문장을 바꾸고(faq_data.py) 03_pgvector.py 로 재적재 → 적중률이 어떻게 변하나? (= 문서 품질이 검색 품질)
