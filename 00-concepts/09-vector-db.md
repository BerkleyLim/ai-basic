# 9. 벡터 유사도 / 벡터 DB

> [← 개념 목록](README.md) · [← 임베딩](08-embedding.md) · [RAG →](10-rag.md)

> ✅ 직접 해 봄 (2026-12-02): pgvector `<=>` 검색, 권한 필터, HNSW `EXPLAIN` → [03 단계](../03-embedding-vectordb/README.md). 테스트 10문항 의미 검색 top3 10/10 vs 키워드 1/10

- **코사인 유사도**: 두 벡터가 같은 방향을 가리키는 정도 (1 에 가까울수록 비슷).
- **벡터 DB**: 벡터를 저장하고 "이 벡터와 가장 가까운 N개" 를 빠르게 찾아주는 DB.
  - **pgvector**: PostgreSQL 확장. 기존 DB 그대로 쓰면서 벡터 컬럼 추가.
  - **Qdrant**: 벡터 검색 전용 DB. 검색 부하가 커지면 고려.

> 비유: 일반 DB 의 `WHERE title LIKE '%환불%'` 는 **글자**가 같은 걸 찾고,
> 벡터 검색의 `ORDER BY embedding <=> 질문벡터` 는 **의미**가 같은 걸 찾는다.

자세한 DB 선택 기준은 [AI 프로젝트 DB 노트](../docs/notes/ai-project-db.md).

---

[← 개념 목록](README.md) · [← 임베딩](08-embedding.md) · [RAG →](10-rag.md)
