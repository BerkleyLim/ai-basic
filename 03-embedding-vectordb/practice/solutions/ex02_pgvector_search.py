"""[정답] 실습 2: pgvector 검색 SQL 직접 쓰기 (권한 필터 포함)

정답본: 이 파일
할 일: TODO 를 채워서 질문과 비슷한 FAQ 를 **SQL 로** 찾는다. 권한(roles)에 따라 결과가 달라져야 한다.
먼저: python 03-embedding-vectordb/03_pgvector.py 를 한 번 실행해 FAQ 를 적재해 둔다 (rag.documents / rag.chunks)
막히면: ../03_pgvector.py 의 SEARCH_SQL, 정답본: solutions/ex02_pgvector_search.py
실행: python 03-embedding-vectordb/practice/solutions/ex02_pgvector_search.py
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import DATABASE_URL, embed, to_pgvector  # noqa: E402

# TODO 1: 검색 SQL 완성
#   - rag.chunks c 와 rag.documents d 를 document_id 로 JOIN
#   - 권한 필터: d.access_role = ANY(%(roles)s)        ← 프롬프트가 아니라 SQL 에서!
#   - 정렬: c.embedding <=> %(q)s::vector  (코사인 거리, 작을수록 비슷)
#   - 개수: LIMIT %(k)s
#   - 가져올 것: d.title, 거리
SEARCH_SQL = """
SELECT d.title, c.embedding <=> %(q)s::vector AS distance
FROM rag.chunks c
JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s)
ORDER BY c.embedding <=> %(q)s::vector
LIMIT %(k)s
"""


def search(conn, question: str, roles: list[str], k: int = 3) -> list[tuple]:
    q = to_pgvector(embed([question])[0])
    return conn.execute(SEARCH_SQL, {"q": q, "roles": roles, "k": k}).fetchall()


with psycopg.connect(DATABASE_URL) as conn:
    question = "배송이 2주 넘게 늦으면 보상 얼마 해줘요?"
    for roles in (["agent"], ["agent", "admin"]):
        print(f"roles={roles}")
        for title, distance in search(conn, question, roles):
            print(f"  거리 {distance:.3f}  {title}")
    # 기대: agent 만일 때는 '보상 기준 (내부)' 가 안 나오고, admin 이 있으면 1등으로 나온다

# 도전: SEARCH_SQL 에 "거리 0.5 보다 가까운 것만" 조건을 추가하면? (관련 없는 질문엔 0건 → '관련 문서 없음' 처리, 04 RAG)
