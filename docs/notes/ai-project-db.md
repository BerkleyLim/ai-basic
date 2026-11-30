# AI 프로젝트에서 쓰는 DB 정리

> 이전 실무 프로젝트 경험을 바탕으로 손으로 정리한 노트를 옮기고, 아래에 보충 설명을 붙였다.

## 노트 원문

### 용도별 DB

| 용도 | 저장소 | 언제 / 무엇을 |
| --- | --- | --- |
| 앱 데이터 | **PostgreSQL** | 사용자, 대화 기록, 문서 정보, 권한 저장 |
| 의미 기반 검색 | **pgvector** (PostgreSQL 확장) / **Qdrant** (별도 벡터 DB) | 문서 조각의 임베딩을 저장하고, 질문과 의미가 비슷한 내용을 찾을 때 |
| 캐시와 임시 상태 | **Redis** | 반복 질문 결과 캐싱, 세션처럼 만료 시간이 있는 데이터 저장 시 |
| 원본 파일 | **S3 같은 Object Storage** | PDF, 이미지, 음성 파일 보관. PostgreSQL 에는 파일 경로와 메타데이터만 둠 |

### 상황별 선택

- **LLM API 를 붙인 챗봇을 만들 때** → PostgreSQL 로 시작 가능
- **내 문서를 찾아서 답변하는 챗봇 (RAG)** → PostgreSQL 이 pgvector 를 지원하는지 확인 후,
  **PostgreSQL + pgvector + 원본 파일 저장소**로 시작
  - 즉 `rag.documents` / `rag.chunks` 처럼 둘 수 있음
- **검색 부하를 앱 DB 와 따로 확장해야 할 때** → Qdrant 를 검토
- **질문 한 번만 보내고 답만 받는 도구** → DB 필요 없음, LLM API 로 가능

---

## 보충 설명

### 왜 "PostgreSQL 하나로 시작"이 좋은가

- 문서 메타데이터(제목, 권한, 작성자)와 벡터가 **같은 DB** 에 있으면, 검색할 때 권한 필터를 **SQL WHERE 한 줄**로 건다.
- 트랜잭션, 백업, 모니터링 등 기존 운영 방식을 그대로 쓴다.
- 벡터 DB 를 따로 두면 "문서는 지웠는데 벡터는 남아 있는" 동기화 문제가 생긴다.

### 최소 스키마 예시

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS rag;

-- 문서 단위 (원본 파일은 S3, 여기는 메타데이터만)
CREATE TABLE rag.documents (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    source_uri  TEXT,              -- s3://bucket/faq/refund.pdf
    access_role TEXT NOT NULL,     -- 이 문서를 볼 수 있는 권한
    created_at  TIMESTAMPTZ DEFAULT now()
);

-- 검색 단위 (문서를 잘게 나눈 조각 + 임베딩)
CREATE TABLE rag.chunks (
    id          BIGSERIAL PRIMARY KEY,
    document_id BIGINT REFERENCES rag.documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,      -- 문서 내 순서
    content     TEXT NOT NULL,     -- 조각 본문 (LLM 에 넣을 텍스트)
    embedding   vector(1024)       -- 차원 수는 임베딩 모델에 따라 다름
);

-- 벡터 검색 인덱스 (없으면 전체 스캔이라 느림)
CREATE INDEX ON rag.chunks USING hnsw (embedding vector_cosine_ops);
```

검색 쿼리:

```sql
SELECT c.content, d.title, d.id
FROM rag.chunks c
JOIN rag.documents d ON d.id = c.document_id
WHERE d.access_role = ANY(:user_roles)          -- 권한 필터 (검색 단계에서!)
ORDER BY c.embedding <=> :question_embedding    -- <=> : 코사인 거리 (작을수록 비슷)
LIMIT 5;
```

### 왜 documents 와 chunks 를 나누나

- **문서**는 사람이 관리하는 단위 (제목, 권한, 원본 링크) → 화면에 "출처"로 보여줄 것
- **조각(청크)** 은 검색하는 단위 → 문서 전체를 통째로 임베딩하면 의미가 뭉개져서 검색이 잘 안 된다
- 1 문서 : N 청크

### pgvector → Qdrant 를 고민하는 시점

- 벡터가 수천만 건 이상, 검색 QPS 가 높아서 **앱 DB 성능에 영향**을 줄 때
- 벡터 검색 전용 기능(고급 필터링, 분산 등)이 필요할 때
- 그 전까지는 pgvector 로 충분하다.

### Redis 캐싱 주의점

- "같은 질문" 판단: 문자열이 완전히 같을 때만 캐시하는 게 안전 (의미가 비슷한 질문 캐시는 오답 위험)
- 문서가 갱신되면 관련 캐시 무효화 필요 → TTL 을 짧게 두는 게 단순
