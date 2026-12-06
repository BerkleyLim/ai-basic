"""
04. 하이브리드 검색 — 의미 검색 + 키워드 검색을 RRF 로 합치기

배우는 것
- 의미 검색은 말투가 달라도 찾지만, **코드·숫자·고유명사**(RT-08, 6,000원) 같은 정확한 단어엔 약할 수 있다.
- 키워드 검색은 정확한 단어엔 강하지만, 말을 바꾸면 못 찾는다. 한국어는 조사("환불은") 때문에 더 약하다.
- 둘을 합치면 서로의 약점을 메운다. 점수 단위가 달라서 **순위로 합친다 (RRF)**.

준비: python 04-rag/02_ingest.py
실행: python 04-rag/04_hybrid.py
"""

import psycopg

from common import DATABASE_URL
from retriever import hybrid_search, keyword_search, vector_search

QUESTIONS = [
    "RT-08 은 어떤 경우에 쓰는 코드예요?",           # 코드 → 키워드가 강할 것
    "물건이 부서져서 왔는데 돈은 누가 내요?",          # 말 바꿈 → 의미가 강할 것
    "6,000원 은 무슨 비용이에요?",                  # 숫자
    "계정 잠기면 얼마나 기다려요?",                   # 둘 다
]


def show(label: str, hits) -> None:
    items = [f"{h.title.split()[0]}>{h.section.split('.')[0]}" for h in hits[:3]]
    print(f"  {label:<6} {items if items else '(없음)'}")


with psycopg.connect(DATABASE_URL) as conn:
    for q in QUESTIONS:
        print(f"■ {q}")
        show("의미", vector_search(conn, q, ["agent"], k=3))
        show("키워드", keyword_search(conn, q, ["agent"], k=3))
        show("하이브리드", hybrid_search(conn, q, ["agent"], k=3))

    # 'simple' 사전이 단어를 어떻게 자르는지 — 한국어 조사 문제 확인
    print("\n■ to_tsvector('simple') 가 자른 단어 (조사가 붙은 채로 남는다)")
    for (tokens,) in conn.execute("SELECT to_tsvector('simple', '환불은 7일 이내에 신청할 수 있습니다 RT-07')"):
        print(f"  {tokens}")
