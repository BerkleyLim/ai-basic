"""
03. pgvector — FAQ 를 벡터로 저장하고 SQL 로 "의미 검색" 하기

배우는 것
- [저장] FAQ → 임베딩(배치) → rag.documents / rag.chunks 에 INSERT (문서 등록은 미리, 한 번)
- [검색] 질문만 임베딩 → ORDER BY embedding <=> 질문벡터 LIMIT k   (<=> = 코사인 거리, 작을수록 비슷)
- 권한 필터는 프롬프트가 아니라 **검색 SQL 의 WHERE** 에서 (노트 원칙)
- 키워드 검색(LIKE) vs 의미 검색 정확도를 테스트 질문 10개로 비교
- HNSW 인덱스와 실행 계획 (EXPLAIN)

준비: docker compose up -d --wait  (pgvector :5433),  ollama pull bge-m3
실행: python 03-embedding-vectordb/03_pgvector.py
"""

import re
import time
from pathlib import Path

import psycopg

from common import DATABASE_URL, EMBEDDING_MODEL, embed, to_pgvector
from faq_data import FAQS, TEST_QUESTIONS

SEARCH_SQL = """
SELECT d.id, d.title, c.content, c.embedding <=> %(q)s::vector AS distance
FROM rag.chunks c
JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s)          -- 권한 필터: 볼 수 없는 문서는 아예 후보에서 뺀다
ORDER BY c.embedding <=> %(q)s::vector       -- 코사인 거리 오름차순 = 유사도 내림차순
LIMIT %(k)s
"""

KEYWORD_SQL = """
SELECT d.id, d.title, c.content
FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s) AND c.content LIKE ANY(%(patterns)s)
LIMIT %(k)s
"""


def load_faqs(conn: psycopg.Connection) -> None:
    """[저장] 스키마 만들고 FAQ 를 임베딩해서 적재. 다시 돌려도 같은 결과가 되게 비우고 넣는다."""
    conn.execute(Path(__file__).with_name("schema.sql").read_text())
    conn.execute("TRUNCATE rag.documents RESTART IDENTITY CASCADE")

    started = time.perf_counter()
    vectors = embed([f["content"] for f in FAQS])  # 22건을 한 번에 (배치)
    embed_sec = time.perf_counter() - started

    with conn.cursor() as cur:
        for faq, vec in zip(FAQS, vectors):
            cur.execute(
                "INSERT INTO rag.documents (title, category, source_uri, access_role) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (faq["title"], faq["category"], f"faq://{faq['id']}", faq["access_role"]),
            )
            doc_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO rag.chunks (document_id, chunk_index, content, embedding, embedding_model) "
                "VALUES (%s, 0, %s, %s::vector, %s)",
                (doc_id, faq["content"], to_pgvector(vec), EMBEDDING_MODEL),
            )
    conn.commit()
    print(f"[적재] FAQ {len(FAQS)}건, 임베딩 {embed_sec:.1f}s, 모델={EMBEDDING_MODEL}\n")


def semantic_search(conn, question: str, roles: list[str], k: int = 3) -> list[tuple]:
    q = to_pgvector(embed([question])[0])  # 질문만 그때그때 임베딩
    return conn.execute(SEARCH_SQL, {"q": q, "roles": roles, "k": k}).fetchall()


def keyword_search(conn, question: str, roles: list[str], k: int = 3) -> list[tuple]:
    words = [w.strip("?.!,") for w in question.split() if len(w) >= 2]
    patterns = [f"%{w}%" for w in words]
    return conn.execute(KEYWORD_SQL, {"roles": roles, "patterns": patterns, "k": k}).fetchall()


def main() -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        load_faqs(conn)

        # 1. 검색 한 번 자세히
        question = "돈 돌려받으려면 며칠 안에 말해야 돼요?"
        print(f"== 질문: {question} ==")
        for doc_id, title, content, dist in semantic_search(conn, question, ["agent"]):
            print(f"  의미  거리 {dist:.3f} (유사도 {1 - dist:.3f})  [{doc_id}] {title}")
        kw = keyword_search(conn, question, ["agent"])
        print(f"  키워드 결과 {len(kw)}건 {[r[1] for r in kw]}\n")

        # 2. 테스트 질문 10개: 의미 검색 vs 키워드 검색 정확도 (= 작은 평가셋, 06 단계로 이어짐)
        print("== 테스트 질문 10개 (기대 FAQ 가 top1 / top3 안에 있나) ==")
        sem_top1 = sem_top3 = kw_top3 = 0
        for q, expected in TEST_QUESTIONS:
            sem_ids = [r[0] for r in semantic_search(conn, q, ["agent"])]
            kw_ids = [r[0] for r in keyword_search(conn, q, ["agent"])]
            sem_top1 += sem_ids[:1] == [expected]
            sem_top3 += expected in sem_ids
            kw_top3 += expected in kw_ids
            mark = "✅" if sem_ids[:1] == [expected] else ("🔸" if expected in sem_ids else "❌")
            print(f"  {mark} {q:<28} 기대 {expected:>2} / 의미 {sem_ids} / 키워드 {kw_ids}")
        n = len(TEST_QUESTIONS)
        print(f"  → 의미 검색 top1 {sem_top1}/{n}, top3 {sem_top3}/{n}  |  키워드 검색 top3 {kw_top3}/{n}\n")

        # 3. 권한 필터: 내부 문서(보상 기준)는 admin 만 검색된다
        q = "배송이 2주 넘게 늦으면 보상 얼마 해줘요?"
        print(f"== 권한 필터: {q} ==")
        for roles in (["agent"], ["agent", "admin"]):
            titles = [r[1] for r in semantic_search(conn, q, roles)]
            print(f"  roles={roles}: {titles}")
        print()

        # 4. 실행 계획: 인덱스를 쓰나?
        q_vec = to_pgvector(embed(["로그인이 안 돼요"])[0])
        plan_sql = "EXPLAIN SELECT id FROM rag.chunks ORDER BY embedding <=> %s::vector LIMIT 3"
        short = lambda line: re.sub(r"'\[[^\]]*\]'", "'[질문벡터 1024개]'", line)  # 벡터 숫자는 줄여서 출력
        print("== EXPLAIN (기본) ==")
        for (line,) in conn.execute(plan_sql, (q_vec,)):
            print("  " + short(line))
        conn.execute("SET enable_seqscan = off")  # 실험용: 전체 스캔을 막아서 HNSW 를 쓰게
        print("== EXPLAIN (enable_seqscan=off) ==")
        for (line,) in conn.execute(plan_sql, (q_vec,)):
            print("  " + short(line))


if __name__ == "__main__":
    main()
