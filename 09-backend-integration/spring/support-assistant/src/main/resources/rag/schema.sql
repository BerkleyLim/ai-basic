-- step06: FAQ·규정 문서 + 조각(청크) + 벡터. 원본: 04-rag/schema.sql
-- 앱 기동 시 spring.sql.init 이 실행한다 (application.yml). 여러 번 돌아도 안전하게 전부 IF NOT EXISTS.
-- JPA 엔티티로 만들지 않는 이유: vector / tsvector GENERATED 컬럼은 Hibernate ddl-auto 가 만들 수 없다 → SQL 로 직접.
-- (Python 04 의 rag.documents / rag.chunks 와 섞이지 않게 이 앱의 support 스키마에 둔다)

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS support;

CREATE TABLE IF NOT EXISTS support.document (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    access_role TEXT NOT NULL,                     -- agent(상담원·고객용) / admin(내부 문서)
    source_uri  TEXT NOT NULL UNIQUE,              -- 출처로 보여줄 값. 같은 값으로 다시 등록하면 교체
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS support.document_chunk (
    id              BIGSERIAL PRIMARY KEY,
    document_id     BIGINT NOT NULL REFERENCES support.document(id) ON DELETE CASCADE,
    chunk_index     INT NOT NULL,
    section         TEXT,                          -- "1. 비밀번호 재설정" (출처를 섹션까지)
    content         TEXT NOT NULL,                 -- 머리말 포함 본문 (임베딩·LLM 에 넣는 텍스트)
    embedding       vector(1024) NOT NULL,         -- bge-m3 = 1024 차원. 모델을 바꾸면 차원도 바뀔 수 있다
    embedding_model TEXT NOT NULL,                 -- 어떤 모델로 만든 벡터인지 → 모델 교체 시 재적재 대상
    content_tsv     tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,   -- 키워드 검색용 (step07)
    UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS document_chunk_embedding_hnsw ON support.document_chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS document_chunk_content_tsv ON support.document_chunk USING gin (content_tsv);
CREATE INDEX IF NOT EXISTS document_access_role ON support.document (access_role);
