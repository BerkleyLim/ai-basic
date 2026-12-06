"""검색기 (Spring 의 Repository 같은 것). 03_rag_answer.py, 04_hybrid.py, app.py 가 같이 쓴다.

- vector_search : 의미 검색 (pgvector <=>)
- keyword_search: 키워드 검색 (PostgreSQL full-text, 'simple' = 띄어쓰기 단위)
- hybrid_search : 둘을 RRF 로 합침 (2025년 이후 RAG 의 기본 구성)
모든 검색에 **권한 필터(WHERE access_role = ANY)** 가 SQL 에 들어 있다. 볼 수 없는 문서는 LLM 입력 후보에서 아예 빠진다.
"""

from dataclasses import dataclass

import psycopg

from common import embed, to_pgvector


@dataclass
class Hit:
    chunk_id: int
    document_id: int
    title: str
    section: str
    source_uri: str
    content: str
    score: float  # vector: 유사도(1-거리), keyword: ts_rank, hybrid: RRF 점수


VECTOR_SQL = """
SELECT c.id, d.id, d.title, c.section, d.source_uri, c.content, 1 - (c.embedding <=> %(q)s::vector) AS score
FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s)
ORDER BY c.embedding <=> %(q)s::vector
LIMIT %(k)s
"""

KEYWORD_SQL = """
SELECT c.id, d.id, d.title, c.section, d.source_uri, c.content, ts_rank(c.content_tsv, query) AS score
FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id,
     to_tsquery('simple', %(tsq)s) AS query
WHERE d.access_role = ANY(%(roles)s) AND c.content_tsv @@ query
ORDER BY score DESC
LIMIT %(k)s
"""


def vector_search(conn: psycopg.Connection, question: str, roles: list[str], k: int = 4) -> list[Hit]:
    q = to_pgvector(embed([question])[0])
    return [Hit(*row) for row in conn.execute(VECTOR_SQL, {"q": q, "roles": roles, "k": k})]


def keyword_search(conn: psycopg.Connection, question: str, roles: list[str], k: int = 4) -> list[Hit]:
    # 질문의 단어들을 OR 로 묶는다. 'simple' 은 조사를 못 떼서 "환불은" 과 "환불" 이 다른 단어 → 한국어 한계
    words = [w.strip("?.!,~") for w in question.split()]
    words = [w for w in words if len(w) >= 2 and w.replace("-", "").isalnum()]
    if not words:
        return []
    tsq = " | ".join(words)
    return [Hit(*row) for row in conn.execute(KEYWORD_SQL, {"tsq": tsq, "roles": roles, "k": k})]


def hybrid_search(conn: psycopg.Connection, question: str, roles: list[str], k: int = 4, rrf_k: int = 60) -> list[Hit]:
    """RRF (Reciprocal Rank Fusion): 점수 대신 **순위**로 합친다. score = Σ 1 / (rrf_k + 순위)
    벡터 점수(0~1)와 키워드 점수(ts_rank)는 단위가 달라서 더하면 안 된다 → 순위만 쓰면 단위 문제가 없다."""
    fused: dict[int, Hit] = {}
    for results in (vector_search(conn, question, roles, k * 2), keyword_search(conn, question, roles, k * 2)):
        for rank, hit in enumerate(results, start=1):
            if hit.chunk_id not in fused:
                fused[hit.chunk_id] = Hit(**{**hit.__dict__, "score": 0.0})
            fused[hit.chunk_id].score += 1 / (rrf_k + rank)
    return sorted(fused.values(), key=lambda h: h.score, reverse=True)[:k]
