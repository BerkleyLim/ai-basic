-- 컨테이너 최초 생성 시 한 번 실행된다.
-- (다시 실행하려면: docker compose down -v && docker compose up -d)

CREATE EXTENSION IF NOT EXISTS vector;   -- pgvector 활성화

-- 노트의 멀티 스키마 구성: 앱 데이터(support)와 RAG 데이터(rag)를 스키마로 분리
CREATE SCHEMA IF NOT EXISTS support;
CREATE SCHEMA IF NOT EXISTS rag;
