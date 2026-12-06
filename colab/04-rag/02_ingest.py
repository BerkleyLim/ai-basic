"""
02. 문서 등록 파이프라인 — 읽기 → 청킹 → 임베딩 → 저장

배우는 것
- 문서 등록은 **질문 처리와 따로** (미리, 배치/비동기). 요청마다 하는 일이 아니다.
- 한 문서의 조각들은 **한 트랜잭션**으로 넣는다 → 반쯤 들어간 문서가 검색되는 일이 없게.
- 임베딩은 배치로 (문서 하나의 조각들을 한 번에).
- 어떤 모델로 만든 벡터인지(embedding_model) 같이 저장 → 모델 교체 시 재적재 대상.

준비: docker compose up -d --wait, ollama pull bge-m3
실행: python 04-rag/02_ingest.py
"""

import time
from pathlib import Path

import psycopg

from chunker import chunk_document, load_all
from common import DATABASE_URL, EMBEDDING_MODEL, embed, to_pgvector

HERE = Path(__file__).parent


def ingest(conn: psycopg.Connection, max_chars: int = 300, overlap: int = 50) -> int:
    conn.execute((HERE / "schema.sql").read_text())
    conn.commit()

    total = 0
    for doc in load_all(HERE / "sample_docs"):
        chunks = chunk_document(doc, max_chars=max_chars, overlap=overlap)
        started = time.perf_counter()
        vectors = embed([c.content for c in chunks])  # 문서 하나의 조각을 한 번에
        with conn.transaction():  # 문서 단위 트랜잭션 (Spring @Transactional 같은 범위)
            doc_id = conn.execute(
                "INSERT INTO rag.documents (title, source_uri, access_role) VALUES (%s, %s, %s) RETURNING id",
                (doc.title, doc.source_uri, doc.access_role),
            ).fetchone()[0]
            for c, v in zip(chunks, vectors):
                conn.execute(
                    "INSERT INTO rag.chunks (document_id, chunk_index, section, content, embedding, embedding_model) "
                    "VALUES (%s, %s, %s, %s, %s::vector, %s)",
                    (doc_id, c.index, c.section, c.content, to_pgvector(v), EMBEDDING_MODEL),
                )
        total += len(chunks)
        print(f"[{doc_id}] {doc.title:<24} 권한={doc.access_role:<5} 조각 {len(chunks)}개  임베딩 {time.perf_counter() - started:.1f}s")
    return total


if __name__ == "__main__":
    with psycopg.connect(DATABASE_URL) as conn:
        n = ingest(conn)
        rows = conn.execute(
            "SELECT d.title, count(*) FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id GROUP BY d.title ORDER BY 1"
        ).fetchall()
    print(f"\n적재 완료: 조각 {n}개, 모델 {EMBEDDING_MODEL}")
    for title, count in rows:
        print(f"  {title}: {count}")
