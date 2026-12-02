-- 03 단계: 문서 / 조각(청크) + 벡터 스키마 (노트: docs/notes/ai-project-db.md)
-- 실행: 03_pgvector.py 가 자동으로 실행한다. 직접 하려면
--   docker exec -i ai-basic-postgres psql -U ai -d ai_basic < 03-embedding-vectordb/schema.sql

CREATE EXTENSION IF NOT EXISTS vector;   -- pgvector (infra/init.sql 에서 이미 켜져 있음)
CREATE SCHEMA IF NOT EXISTS rag;

-- 문서: 사람이 관리하는 단위 (제목, 권한, 원본 위치) → 화면에 "출처" 로 보여줄 것
CREATE TABLE IF NOT EXISTS rag.documents (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    category    TEXT,
    source_uri  TEXT,                         -- 예: faq://refund/1, 원본 파일 경로
    access_role TEXT NOT NULL,                -- 이 문서를 볼 수 있는 권한 (agent / admin)
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 조각(청크): 검색하는 단위. 1 문서 : N 조각 (03 에서는 FAQ 1건 = 조각 1개)
CREATE TABLE IF NOT EXISTS rag.chunks (
    id              BIGSERIAL PRIMARY KEY,
    document_id     BIGINT NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
    chunk_index     INT NOT NULL,             -- 문서 안에서 몇 번째 조각인지
    content         TEXT NOT NULL,            -- LLM 에 넣을 본문
    embedding       vector(1024) NOT NULL,    -- bge-m3 = 1024 차원. 모델이 바뀌면 차원도 바뀔 수 있다
    embedding_model TEXT NOT NULL,            -- 어떤 모델로 만든 벡터인지 (모델 교체 시 재적재 대상 찾기)
    UNIQUE (document_id, chunk_index)
);

-- 벡터 인덱스 (HNSW, 코사인 거리). 없으면 모든 행과 거리를 계산(전체 스캔)한다
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON rag.chunks USING hnsw (embedding vector_cosine_ops);

-- 권한 필터용 (검색 SQL 의 WHERE d.access_role = ANY(...))
CREATE INDEX IF NOT EXISTS documents_access_role ON rag.documents (access_role);
