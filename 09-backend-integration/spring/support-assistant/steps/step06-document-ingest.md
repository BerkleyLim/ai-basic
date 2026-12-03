# Step 06. FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)

> 목표: FAQ·규정 문서를 **조각(청크)으로 나누고 → 임베딩(숫자 벡터)으로 바꿔 → PostgreSQL(pgvector)에 저장**한다. 검색과 초안은 다음 step07. 이번 step 은 "넣기" 만.
> 선행: [step05](step05-mcp-server.md), Python [03 임베딩·벡터DB](../../../../03-embedding-vectordb/README.md), [04 RAG](../../../../04-rag/README.md) (`chunker.py`, `02_ingest.py`, `schema.sql` 이 원본), [08 DESIGN.md](../../../../08-integration/DESIGN.md#옮길-때-꼭-지킬-것-지금까지-실제로-난-사고)
> 실습: [연습장 step06](../../practice/README.md) (`MarkdownChunker` 청커, 테스트 6개)

> 📌 노트 인용 — [문서 등록은 별도](../../../../docs/notes/rag-support-assistant.md#문서-등록은-별도)
>
> - 등록 시 본문을 조각으로 나누고 임베딩을 만들어 `rag.chunks` 에 저장
> - 이후 질문이 들어오면 **질문만 임베딩**해서 이미 저장해 둔 문서 조각과 비교
>
> → 문서 등록은 상담원의 "초안 만들기" 요청과 **따로**, 미리 한다. 이 앱에서는 관리자용 API `POST /documents` 로.

새 용어 한 줄 정리

- **청크(chunk, 조각)**: 문서를 검색하기 좋은 크기로 자른 한 토막. 검색 결과와 출처의 단위.
- **임베딩(embedding)**: 문장 → 숫자 1024개짜리 벡터. 뜻이 비슷한 문장은 벡터도 가깝다. 모델 = `bge-m3` (Ollama).
- **pgvector**: PostgreSQL 확장. `vector(1024)` 컬럼 타입과 "가까운 순 정렬"(`<=>` 코사인 거리)을 준다.
- **hnsw 인덱스**: 벡터용 인덱스. B-Tree 가 "같은 값" 을 빨리 찾듯, "가까운 벡터" 를 빨리 찾는다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    ADM["관리자<br/>POST /documents<br/>POST /documents/sample"] --> DC["DocumentController"]
    DC --> IS["DocumentIngestService"]
    IS -- "1. 청킹 (메모리)" --> CH["MarkdownChunker<br/>(04 chunker.py 와 글자까지 같게)"]
    IS -- "2. 임베딩 (트랜잭션 밖)" --> EC{{"EmbeddingClient<br/>Ollama bge-m3 /v1/embeddings"}}
    IS -- "3. 짧은 트랜잭션<br/>삭제 → insert" --> DR["DocumentRepository<br/>(JdbcTemplate, ?::vector)"]
    DR --> DB[("support.document<br/>support.document_chunk<br/>vector(1024) + hnsw")]

    UI["상담원 초안 (step01~04)"] -.-> RET["문서 검색 + 출처<br/>step07"]
    RET -.-> DB

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class ADM,DC,IS,CH,EC,DR,DB done
    class RET todo
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class DocumentController {
        +ingest(IngestRequest) 201
        +ingestSamples()
        +findAll()
    }
    class DocumentIngestService {
        +ingest(SourceDocument) IngestResponse
        +ingestSamples() List
        +findAll() List
    }
    class MarkdownChunker {
        <<순수 함수>>
        +parse(fileName, sourceUri, text) SourceDocument
        +splitSections(body) List~Section~
        +splitLong(text, maxChars, overlap) List~String~
        +chunk(title, body, maxChars, overlap) List~Chunk~
    }
    class EmbeddingClient {
        <<interface>>
        +embed(texts) List~float[]~
        +model() String
        +dimensions() int
    }
    class OpenAiCompatibleEmbeddingClient
    class DocumentRepository {
        <<JdbcTemplate>>
        +deleteBySourceUri(uri)
        +insertDocument(doc) long
        +insertChunks(id, chunks, vectors, model)
        +findAll()
    }
    class SampleDocuments {
        +load() classpath:docs/*.md
    }
    DocumentController --> DocumentIngestService
    DocumentIngestService --> MarkdownChunker
    DocumentIngestService --> EmbeddingClient
    DocumentIngestService --> DocumentRepository
    DocumentIngestService --> SampleDocuments
    EmbeddingClient <|.. OpenAiCompatibleEmbeddingClient
```

## 흐름

```mermaid
sequenceDiagram
    participant A as 관리자
    participant S as DocumentIngestService
    participant E as 임베딩 서버 (Ollama bge-m3)
    participant D as PostgreSQL
    A->>S: POST /documents {title, accessRole, sourceUri, body}
    S->>S: 1. MarkdownChunker.chunk (## 섹션 → 300자 + overlap 50, 머리말)
    S->>E: 2. POST /v1/embeddings {"model":"bge-m3","input":[조각들]} (트랜잭션 밖)
    E-->>S: data[i].embedding (1024 차원 확인, 아니면 즉시 예외)
    S->>D: 3. BEGIN — 같은 source_uri DELETE → document INSERT → chunk batch INSERT — COMMIT
    S-->>A: 201 {id, title, accessRole, chunkCount, embeddingModel}
    Note over S,E: 임베딩 실패 → 503 {stage:"embedding"}, 3 으로 안 감 = DB 는 이전 버전 그대로
```

## 추가 / 변경한 파일

| 파일 | 역할 | Python 대응 |
| --- | --- | --- |
| `src/main/resources/docs/*.md` (4개) | 샘플 FAQ·규정 문서 (04 `sample_docs` **복사본**, front matter 포함). `internal_compensation.md` 는 `access_role: admin` (내부 문서) | `04-rag/sample_docs/` |
| `src/main/resources/rag/schema.sql` | `support.document`, `support.document_chunk` (vector(1024), tsvector GENERATED), hnsw·gin 인덱스. 전부 `IF NOT EXISTS` | `04-rag/schema.sql` |
| `application.yml` | `spring.sql.init` (기동 시 schema.sql 실행, 실패하면 앱이 안 뜸), `rag.embedding.*`, `rag.chunk.*` | `common.py` 설정 |
| `rag/RagProperties`, `rag/RagConfig` | 설정 바인딩, `EmbeddingClient` Bean | `common.py` |
| `rag/chunk/MarkdownChunker` | 청커 (순수 함수) | `04-rag/chunker.py` |
| `rag/embedding/EmbeddingClient`, `OpenAiCompatibleEmbeddingClient` | OpenAI 호환 `/embeddings` 배치 호출, 차원 검사 | `common.embed()` |
| `rag/embedding/Embedding*Exception` (3개) | 연결 실패·시간 초과(503) / 서버 오류(502) / 차원 불일치(500) | |
| `rag/document/DocumentIngestService` | 청킹 → 임베딩(트랜잭션 밖) → 짧은 트랜잭션 교체 | `04-rag/02_ingest.py` |
| `rag/document/DocumentRepository` | JdbcTemplate, `?::vector` | `to_pgvector` + INSERT |
| `rag/document/DocumentController`, `DocumentDto`, `SampleDocuments` | API, 요청 검증, 샘플 로딩 | |
| `common/GlobalExceptionHandler`, `common/BadRequestException` | 임베딩 예외 → 503/502/500 + `stage: "embedding"`, 빈 문서 → 400 | |
| `scripts/step06-top3.sh` | 확인용: 질문 임베딩 → SQL 코사인 거리 top3 (step07 예고) | `04-rag/retriever.py` 의 벡터 검색 부분 |
| `test/.../rag/**` | 청커 5개, 임베딩 클라이언트 4개(가짜 서버), 등록 순서 3개, API 4개 | |

의존성 추가 없음 (vector 는 문자열 + `?::vector`, 가짜 임베딩 서버는 JDK `HttpServer`).

## 핵심 포인트

### 1. 청커는 Python 과 "글자까지" 같게

검색 품질은 조각을 어떻게 자르느냐에 크게 좌우된다. 언어를 옮기다 자르는 규칙이 조금이라도 달라지면 04 에서 잰 검색 품질이 그대로 성립하지 않는다. 그래서 **Python 실측값(4/3/5/5 = 17조각, 첫 조각 전문)을 테스트에 그대로** 넣었다.

옮길 때 조심한 곳 (Java ↔ Python 차이):

| Python | Java | 주의 |
| --- | --- | --- |
| `text.splitlines()` | `text.lines()` | `split("\n")` 은 `\r\n` 을 다르게 자른다 |
| `s.strip()` | `s.strip()` | `trim()` 은 유니코드 공백을 못 지운다 |
| `current[-overlap:]` | `substring(max(0, len - overlap))` | 문자(char) 단위. 샘플은 BMP 한글이라 같다 (이모지 등 서로게이트 문자는 다를 수 있음) |
| `re.match(..., re.S)` | `Pattern.DOTALL` + `find()` | front matter |

> 샘플 문서는 섹션이 전부 300자 이하라 overlap 이 실제로는 안 쓰인다. 그래서 overlap 은 짧은 가짜 문장(max 25, overlap 5)으로 Python 결과와 맞춰 테스트했다.

### 2. 임베딩은 트랜잭션 밖, 저장은 짧은 트랜잭션 하나

```java
List<float[]> vectors = embeddingClient.embed(contents);   // 2. 수 초 ~ 수십 초. DB 커넥션 안 잡음
Long id = tx.execute(status -> {                            // 3. 밀리초
    repository.deleteBySourceUri(doc.sourceUri());          //    재등록 = 교체 (멱등)
    long documentId = repository.insertDocument(doc);
    repository.insertChunks(documentId, chunks, vectors, embeddingClient.model());
    return documentId;
});
```

- `@Transactional` 메서드 안에서 임베딩을 부르면, 임베딩 서버가 느려질 때 **커넥션 풀(HikariCP 기본 10개)** 이 금방 바닥난다 → 문의 CRUD 까지 멈춘다 (step01 과 같은 원칙).
- 삭제와 insert 가 한 트랜잭션 → 검색하는 쪽은 "옛 버전 전체" 아니면 "새 버전 전체" 만 본다. 반쯤 들어간 문서가 없다.
- 테스트(`DocumentIngestServiceTest`)로 순서를 고정: `embed → getTransaction → delete → insert → commit`, 임베딩 실패 시 DB·트랜잭션 **호출 0번**.

### 3. 차원 검사 — 모델 교체 사고를 입구에서 막는다

`bge-m3` = 1024 차원, 테이블 = `vector(1024)`. 누군가 `EMBEDDING_MODEL` 을 768 차원 모델로 바꾸면 INSERT 에서 DB 오류가 나거나(운이 좋으면), 검색 시 엉뚱한 결과가 난다. 응답 벡터 길이가 설정 `dimensions` 와 다르면 **DB 에 가기 전에 즉시 예외** (500, `stage: "embedding"`). 모델을 바꿀 땐 테이블 차원 + 설정 + **전체 재등록**을 같이 한다 (그래서 조각마다 `embedding_model` 을 저장).

### 4. 장애는 "어느 단계" 인지 알려 준다 (DESIGN 5)

| 상황 | HTTP | 응답 |
| --- | --- | --- |
| 임베딩 서버 다운 / 시간 초과 | 503 | `{"detail": "임베딩 서버에 연결할 수 없습니다...", "stage": "embedding"}` |
| 모델 이름 틀림 등 서버 오류 | 502 | `stage: "embedding"` |
| 차원 불일치 | 500 | `stage: "embedding"` |
| accessRole 이 agent/admin 아님, body 비었음 | 400 | Bean Validation |
| 본문에 내용 있는 섹션이 없음 (`# 제목` 만) | 400 | `BadRequestException` |

LLM 장애(step01b)와 임베딩 장애는 고칠 곳이 다르다 (둘 다 Ollama 지만 운영에서는 서버가 따로일 수 있다). 로그도 "연결 실패" 와 "시간 초과" 를 나눠 찍는다 (step04 교훈).

### 5. JPA 대신 SQL + JdbcTemplate

`vector`, `tsvector GENERATED` 컬럼은 Hibernate `ddl-auto` 가 만들 수 없다. 그래서

- 테이블: `rag/schema.sql` 을 `spring.sql.init.mode: always` 로 기동 때마다 실행 (`IF NOT EXISTS` 라 안전, `continue-on-error: false` 라 실패하면 앱이 안 뜸 = 문제를 바로 안다). 실무라면 Flyway 마이그레이션 자리.
- 저장: `float[]` → `"[0.1,0.2,...]"` 문자열 → SQL 의 `?::vector` 가 변환. 의존성(pgvector-java, hibernate-vector) 없이 된다.
- 테이블 위치: Python 04 가 쓰는 `rag.documents` / `rag.chunks` 와 섞이지 않게 **이 앱의 `support` 스키마**에 둔다 (Node `support_node`, Python `support_py` 도 각자).

### 6. 기동 시 자동 등록은 안 한다

임베딩 서버가 꺼져 있어도 문의 CRUD·초안 기능은 떠야 한다. 샘플은 `POST /documents/sample` 로 필요할 때 넣는다 (재등록 = 교체라 여러 번 눌러도 17조각).

## 실행 & 확인

```bash
docker compose up -d --wait                       # 저장소 루트. pgvector pg17 :5433
ollama pull bge-m3                                # 한 번만
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun

curl -s -X POST localhost:8090/documents/sample | python3 -m json.tool --no-ensure-ascii
curl -s localhost:8090/documents | python3 -m json.tool --no-ensure-ascii
curl -s -X POST localhost:8090/documents -H 'Content-Type: application/json' \
  -d '{"title":"포인트 안내","accessRole":"agent","sourceUri":"docs/point.md","body":"## 1. 적립\n결제 금액의 1%를 적립합니다."}'
curl -s -X POST localhost:8090/documents -H 'Content-Type: application/json' \
  -d '{"title":"x","accessRole":"guest","sourceUri":"x","body":"## a\nb"}'      # 400

# DB 확인
docker exec ai-basic-postgres psql -U ai -d ai_basic -c \
  "SELECT d.title, count(*), min(vector_dims(c.embedding)), max(c.embedding_model)
     FROM support.document_chunk c JOIN support.document d ON d.id = c.document_id GROUP BY d.title"

./gradlew test --tests "*rag*"
```

## 실제로 돌려본 결과 (2026-12-03, Ollama bge-m3, PC 부하 매우 높음 — load average 450 안팎)

| 확인 | 결과 |
| --- | --- |
| `./gradlew test` | ✅ 29개 전부 통과 (새로 16개: 청커 5 · 임베딩 클라이언트 4 · 등록 순서 3 · API 4). Ollama 없이 돈다 |
| 기동 | `spring.sql.init` 이 `rag/schema.sql` 실행 → `support.document_chunk` 에 `vector(1024)`, `content_tsv` GENERATED, hnsw·gin 인덱스 생성 확인 (`\d`) |
| `POST /documents/sample` | ✅ 계정 및 보안 안내 4 · 보상 및 예외 처리 기준 (내부) 3 · 환불 및 반품 규정 5 · 배송 안내 5 = **17조각**, 내부 문서는 `accessRole: admin` |
| DB | `count(*) = 17`, `vector_dims(embedding)` 최소·최대 모두 **1024**, `embedding_model = bge-m3`, `source_uri = docs/<파일 이름>` |
| 청커가 Python 과 같은가 | DB 에 저장된 17조각의 (제목, index, 섹션, 본문) 을 `04-rag/chunker.py` 결과와 비교 → **완전히 같음** (`py == db → True`) |
| 재등록 | 한 번 더 `POST /documents/sample` → id 5~8 로 바뀌고 조각은 여전히 17 (교체, 멱등) |
| 임베딩 시간 | 첫 문서 **107s** (모델을 메모리에 올리는 시간 + 부하), 그다음 문서들은 3~3.5s. 두 번째 등록은 4개 전체 5.7s |
| `POST /documents` | 201 `{"chunkCount":1,...}`. 같은 `sourceUri` 로 2섹션 본문 다시 → id 가 바뀌고 조각 2개 (교체) |
| 400 | `accessRole: "guest"` / `body: ""` → 400 (Bean Validation), `"# 제목만"` → 400 "등록할 내용이 없습니다" (임베딩 호출 안 함) |
| 임베딩 서버 다운 흉내 (`EMBEDDING_BASE_URL=http://localhost:59999/v1` 로 기동) | ✅ **503** `{"detail":"임베딩 서버에 연결할 수 없습니다...","stage":"embedding"}`, 로그 `임베딩 서버 연결 실패 (서버 다운·네트워크 확인): http://localhost:59999/v1`. **DB 는 17조각 그대로**, 앱은 정상 기동(`GET /tickets` 200) |

### step07 예고: 질문 하나로 가까운 조각 top3 (검색 API 없이 SQL 로)

`bash scripts/step06-top3.sh "비밀번호를 바꿨는데 로그인이 안 돼요"` — 질문을 같은 bge-m3 로 임베딩 → `ORDER BY embedding <=> 질문벡터` (코사인 거리, 작을수록 비슷)

| 순위 | 거리 | 문서 > 섹션 | 권한 |
| --- | --- | --- | --- |
| 1 | 0.3545 | 계정 및 보안 안내 > 1. 비밀번호 재설정 | agent |
| 2 | 0.3827 | 계정 및 보안 안내 > 2. 계정 잠금 | agent |
| 3 | 0.4542 | 계정 및 보안 안내 > 3. 개인정보 변경 | agent |

- ✅ step04 문의 2(로그인 오류) 초안에서 빠졌던 "비밀번호 찾기" 안내가 1위 조각에 있다 → step07 에서 이 조각을 근거로 넣는다.
- 지금 SQL 에는 **권한 필터가 없다** (내부 문서도 후보). step07 에서 `WHERE d.access_role = 'agent'` 를 **검색 SQL 에** 넣는다 (DESIGN 1: 내부 보상 금액 유출 사고).

## 실습 과제

- [ ] 연습장 step06: `MarkdownChunker` (`./gradlew test --tests "*step06*"` 초록 6개)
- [ ] `rag.chunk.max-chars` 를 120 으로 바꿔 샘플을 다시 등록 → 조각 수와 위 top3 가 어떻게 바뀌는지 기록 (작게 자르면 머리말 비율이 커진다)
- [ ] `EMBEDDING_MODEL` 을 다른 임베딩 모델(예: 768 차원)로 바꿔 등록 → 500 `stage: "embedding"` 과 로그의 "차원 불일치" 확인
- [ ] 같은 `sourceUri` 로 본문을 바꿔 두 번 등록 → `GET /documents` 의 id 가 바뀌고 조각 수가 새 본문 기준인지 (교체 확인)

## 다음

→ [Step 07. 문서 검색 기반 초안 + 출처](step07-rag-draft.md) (질문 임베딩 → 권한 필터 SQL(`access_role`) → 하이브리드 검색 → 초안, 출처는 백엔드가 검색 결과로)
