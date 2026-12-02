-- 04 단계 스키마: 03 의 rag.documents / rag.chunks 에 섹션·키워드 검색 컬럼을 더한 버전
-- 02_ingest.py 가 실행한다. 03 과 같은 테이블을 쓰므로 **다시 만든다** (03 을 다시 돌렸다면 02_ingest.py 를 다시 실행)

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS rag;

DROP TABLE IF EXISTS rag.chunks;
DROP TABLE IF EXISTS rag.documents;

CREATE TABLE rag.documents (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    category    TEXT,
    source_uri  TEXT,                         -- 출처 링크로 화면에 보여줄 값
    access_role TEXT NOT NULL,                -- agent / admin
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE rag.chunks (
    id              BIGSERIAL PRIMARY KEY,
    document_id     BIGINT NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
    chunk_index     INT NOT NULL,
    section         TEXT,                     -- "3. 상품 불량 및 오배송" (출처를 섹션까지 보여주려고)
    content         TEXT NOT NULL,            -- 머리말 포함 본문
    embedding       vector(1024) NOT NULL,
    embedding_model TEXT NOT NULL,
    -- 키워드 검색용 (하이브리드 검색). 'simple' = 띄어쓰기 단위로 자름 (한국어 형태소 분석은 안 함)
    content_tsv     tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    UNIQUE (document_id, chunk_index)
);

CREATE INDEX chunks_embedding_hnsw ON rag.chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunks_content_tsv ON rag.chunks USING gin (content_tsv);
CREATE INDEX documents_access_role ON rag.documents (access_role);
