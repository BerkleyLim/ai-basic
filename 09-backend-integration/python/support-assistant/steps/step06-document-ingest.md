# Step 06 (Python). FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)

> 목표: 규정 문서(Markdown)를 **조각(청크)으로 나누고 → 임베딩(문장을 숫자 1024개짜리 벡터로 바꾼 것)을 만들어 → PostgreSQL pgvector 에 저장**한다. RAG 의 "넣기" 절반. 검색·초안은 step07.
> 알고리즘·스키마·API 는 Spring·Node step06 과 같다 (세 언어 공통 명세). 청커 결과는 원본 [04-rag/chunker.py](../../../../04-rag/chunker.py) 와 **글자까지 같다** (샘플 4개 → 17조각).
> Python 판에서 달라지는 점: JPA 대신 SQL + `%s::vector` 문자열, `@Transactional`/`TransactionTemplate` 대신 `with conn.transaction():` 블록, Bean Validation 대신 서비스에서 직접 검증해 400.
> 선행: [step05](step05-mcp-server.md), [04 RAG](../../../../04-rag/README.md) (`02_ingest.py`), [개념: 임베딩·벡터 검색](../../../../00-concepts/README.md) · 실습: [연습장 step06](../../practice/README.md) (청커, 테스트 7개)

> 📌 노트 인용 — [문서 등록은 별도](../../../../docs/notes/rag-support-assistant.md#문서-등록은-별도)
>
> - 등록 시 본문을 조각으로 나누고 임베딩을 만들어 `rag.chunks` 에 저장
> - 이후 질문이 들어오면 **질문만 임베딩**해서 이미 저장해 둔 문서 조각과 비교
>
> → 이 앱에서는 `rag` 스키마 대신 언어별 스키마 `support_py` 안에 `document` / `document_chunk` 를 둔다 (Spring `support`, Node `support_node` 와 안 섞이게). "질문만 임베딩해서 비교" 는 step07 이고, 이번 step 끝에서 SQL 로 한 번 미리 찍어 본다.

## 용어 한 줄씩

- **청크(조각)**: 문서를 `## 섹션` 단위로 자른 한 덩어리. 임베딩·검색·출처 표시의 단위.
- **임베딩**: 문장 → 숫자 1024개 (bge-m3). 뜻이 비슷하면 벡터도 가깝다. 질문과 문서 조각을 **같은 모델**로 만들어야 비교가 된다.
- **pgvector**: PostgreSQL 확장. `vector(1024)` 타입 + 거리 연산자 `<=>`(코사인 거리, 작을수록 가깝다) + HNSW 인덱스(근사 최근접 검색).
- **멱등(idempotent)**: 같은 요청을 몇 번 보내도 결과가 같다. 여기서는 "같은 `sourceUri` 로 다시 등록 = 교체".

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph INGEST["step06: 넣기 (이번 step)"]
        D["docs/*.md<br/>또는 POST /documents"] --> C["chunker<br/>(순수 함수, 메모리)"]
        C --> E{{"EmbeddingClient<br/>POST /v1/embeddings<br/>(DB 연결 없이)"}}
        E --> T["짧은 트랜잭션<br/>DELETE 같은 sourceUri<br/>INSERT document + chunks"]
        T --> V[("support_py.document<br/>support_py.document_chunk<br/>vector(1024) + tsvector")]
    end
    subgraph SEARCH["step07: 찾기 + 초안 (다음)"]
        Q["문의"] --> QE{{"질문 임베딩"}} --> S["검색 SQL<br/>(권한 필터 + 거리 순)"] --> L{{"LlmClient<br/>초안"}}
    end
    V -.-> S

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class D,C,E,T,V done
```

### 구조

```mermaid
classDiagram
    direction LR
    class router {
        <<module app/rag/router.py>>
        POST /documents → 201
        GET /documents
        POST /documents/sample
    }
    class DocumentService {
        +register(request) DocumentResponse
        +find_all() list[DocumentSummary]
        +register_samples() list[DocumentSummary]
        -_ingest(doc) 청킹→임베딩→트랜잭션
        -_validate(request) 400
    }
    class chunker {
        <<module, 순수 함수>>
        parse_markdown(text, default_title, source_uri) Document
        split_sections(body)
        split_long(text, max_chars, overlap)
        chunk_document(doc, 300, 50) list[Chunk]
    }
    class EmbeddingClient {
        <<ABC>>
        +model : str
        +embed(texts) list[list[float]]
    }
    class OpenAiCompatibleEmbeddingClient {
        httpx connect 5s / read 120s
        차원 검사 (dims 1024)
    }
    class repository {
        <<module app/rag/repository.py>>
        init_schema(conn)
        replace(conn, doc, chunks, vectors, model)
        find_all(conn)
    }
    router --> DocumentService
    DocumentService --> chunker
    DocumentService --> EmbeddingClient
    DocumentService --> repository
    EmbeddingClient <|.. OpenAiCompatibleEmbeddingClient
```

### 테이블

```mermaid
erDiagram
    DOCUMENT ||--o{ DOCUMENT_CHUNK : "ON DELETE CASCADE"
    DOCUMENT {
        bigint id PK
        text title
        varchar access_role "agent / admin (step07 검색 SQL 의 권한 필터)"
        text source_uri UK "재등록 기준 = 출처 표시 값"
        timestamptz created_at
    }
    DOCUMENT_CHUNK {
        bigint id PK
        bigint document_id FK
        int chunk_index "문서 안 0부터, UNIQUE(document_id, chunk_index)"
        text section
        text content "머리말 포함"
        vector embedding "vector(1024) NOT NULL, hnsw cosine"
        text embedding_model "bge-m3"
        tsvector content_tsv "GENERATED (simple), gin — step07 하이브리드용"
    }
```

## 흐름

```
POST /documents/sample
  → docs/*.md 4개를 파일 이름 순으로
  → 문서마다:
      1. chunk_document(doc)                       메모리. "[계정 및 보안 안내 > 1. 비밀번호 재설정]\n로그인 화면의..."
      2. embedding.embed([조각 4개])                POST {EMBEDDING_BASE_URL}/embeddings  (DB 연결 없음)
         → 벡터 4개 × 1024. 차원이 설정과 다르면 여기서 멈춤 (DB 에 안 감)
      3. with db.connection() as conn, conn.transaction():
             DELETE FROM document WHERE source_uri = 'docs/account_security.md'   (조각은 CASCADE)
             INSERT document → id
             INSERT document_chunk × 4  (embedding = '[0.01,...]'::vector)
  ← [{id, title, accessRole, sourceUri, chunkCount, embeddingModel}, ...]

임베딩 서버가 죽었으면 → 2 에서 EmbeddingUnavailableError → 503 {"stage": "embedding"}, DB 는 이전 버전 그대로
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `docs/*.md` (4개) | 샘플 규정 문서. `04-rag/sample_docs` 를 **복사** (앱이 다른 폴더에 의존하지 않게). front matter 포함 그대로, `internal_compensation.md` 는 `access_role: admin` | `src/main/resources/docs/` |
| `app/rag/chunker.py` | 청커 (순수 함수). 원본 알고리즘을 import 없이 다시 씀 | `MarkdownChunker` |
| `app/rag/repository.py` | DDL (`CREATE EXTENSION vector` + 테이블 2개 + hnsw·gin 인덱스), `replace`, 목록 SQL | schema SQL + `JdbcTemplate` |
| `app/rag/service.py` | `DocumentService` — **청킹 → 임베딩(트랜잭션 밖) → 짧은 트랜잭션**, 400 검증 | `DocumentIngestService` |
| `app/rag/models.py`, `app/rag/router.py` | DTO, `/documents` API 3개 | `DocumentDto`, `DocumentController` |
| `app/ai/embedding_client.py` | `EmbeddingClient` ABC (`LlmClient` 와 같은 자리) | `EmbeddingClient` |
| `app/ai/openai_compatible_embedding.py` | httpx 구현: 배치 요청, index 순 정렬, **차원 검사**, 에러 변환 | `OpenAiCompatibleEmbeddingClient` |
| `app/ai/errors.py` | `EmbeddingUnavailableError`(503) / `EmbeddingServerError`(502) / `EmbeddingDimensionError`(500) | 같은 이름의 예외 |
| `app/common/errors.py` | `BadRequestError` → 400, 임베딩 예외 → problem+json 에 `stage: "embedding"` | `@RestControllerAdvice` |
| `app/common/config.py` | `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMS`, `EMBEDDING_TIMEOUT` (기본값 있음 → 기존 테스트의 `Settings(...)` 그대로) | `application.yml` |
| `app/dependencies.py`, `app/main.py` | `get_embedding_client`(싱글톤), `get_document_service`, lifespan 에서 테이블 생성 + 종료 시 `close()`, 라우터 등록 | `@Bean`, `@Configuration` |
| `scripts/step06_peek_search.py` | 확인용: 질문 임베딩 → 코사인 거리 top3 (step07 예고. API 아님) | (확인용 테스트) |
| `tests/test_chunker.py` (7), `tests/test_embedding_client.py` (5), `tests/test_documents_api.py` (9) | 17조각·첫 조각 글자·overlap·front matter 없음 / 차원 불일치·다운·타임아웃 / 순서·실패 시 저장 안 함·400·503 | `*Test` |

패키지 추가 없음 (httpx, psycopg 3 그대로. `pgvector` 파이썬 패키지 없이 문자열로).

## 핵심 포인트

### 1. 임베딩은 트랜잭션 **밖**에서, 저장은 짧게 한 번에

```python
chunks = chunk_document(doc, self._max_chars, self._overlap)              # 1. 메모리
vectors = self._embedding.embed([c.content for c in chunks])            # 2. DB 연결 없이 (처음엔 84초 걸렸다, 아래 실측)
with self._db.connection() as conn, conn.transaction():                 # 3. BEGIN … COMMIT
    doc_id = repository.replace(conn, doc, chunks, vectors, model)
```

- step01 의 "LLM 호출은 `@Transactional` 밖" 과 같은 원칙. 임베딩 서버가 느리면(모델 로딩, 부하) 그동안 DB 연결·잠금을 들고 있게 된다.
- 임베딩이 실패하면 3 으로 가지 않는다 → **이전 버전이 그대로 남는다**. 삭제와 삽입이 한 트랜잭션이라 "지웠는데 새 것은 아직 없음" 상태가 검색에 보이지 않는다.
- 테스트 `test_임베딩은_트랜잭션_밖에서_먼저` 가 순서(`embed → connect → begin → replace → commit`)를, `test_임베딩이_실패하면_DB_에_손대지_않는다` 가 "연결도 안 연다" 를 고정한다.

### 2. vector 타입은 문자열 + `::vector`

psycopg 는 `vector` 타입을 모른다. `pgvector` 파이썬 패키지(어댑터)를 넣는 대신 `'[0.0123,-0.04,...]'` 문자열을 만들어 SQL 에서 캐스팅한다 (Spring 의 `?::vector` 와 같은 방법).

```python
"INSERT ... VALUES (%s, %s, %s, %s, %s::vector, %s)"     # to_pgvector(v) = "[" + ",".join(repr(x)) + "]"
```

`repr(float)` 라 정밀도 손실이 없다 (04 의 `to_pgvector` 는 소수 6자리로 잘랐다 — 검색 순위에는 영향 거의 없음).

### 3. 차원 검사 — "모델은 바꿨는데 테이블은 1024" 사고 방지

`EMBEDDING_MODEL` 만 바꾸면(예: 768차원 모델) INSERT 에서 `expected 1024 dimensions, not 768` 으로 터진다. 그것도 **이미 임베딩 비용을 다 쓴 뒤에**. 그래서 클라이언트가 응답을 받자마자 `len(v) != embedding_dims` 면 `EmbeddingDimensionError`(500, stage=embedding) 로 멈춘다. 재시도해도 안 낫는 **설정 사고**라 503 이 아니라 500. 모델 교체 = 테이블 차원 변경 + 전체 재적재 (`embedding_model` 컬럼이 재적재 대상을 알려 준다).

### 4. 장애 위치를 응답에 — `stage: "embedding"`

같은 Ollama 라도 생성 모델(qwen2.5)과 임베딩 모델(bge-m3)은 **따로 죽을 수 있다** (모델 미설치, 메모리 부족으로 언로드). 예외를 `LlmUnavailableError` 와 나눠서 운영자가 응답·로그만 보고 어디를 볼지 안다 (DESIGN "옮길 때 꼭 지킬 것" 5: 임베딩 장애 = 검색 장애).

```json
{"type":"about:blank","title":"Service Unavailable","status":503,"detail":"임베딩 서버에 연결할 수 없습니다. ...","stage":"embedding"}
```

### 5. 400 은 서비스에서 — FastAPI 기본 422 를 피한 이유

지금까지 Python 판은 검증 실패가 FastAPI 기본 **422** 였다 (Spring 은 400). 이번 API 는 명세가 400 이라, `DocumentRequest` 필드를 일부러 전부 `str | None = None` 으로 열어 두고 `DocumentService._validate` 에서 `BadRequestError` → 400 problem+json 으로 돌려준다 (빠진 필드·빈 값·`accessRole` 이 agent|admin 아님·제목 줄만 있어서 조각 0개). JSON 자체가 깨진 요청만 FastAPI 422 로 남는다.

### 6. 청커는 원본과 글자까지 같게 — 그리고 샘플은 overlap 을 안 탄다

- 샘플 4개 모두 섹션이 300자 이하(가장 긴 섹션 = 161자) → **긴 섹션 나누기·overlap 은 샘플에서 한 번도 안 일어난다**. 그래서 overlap 은 인위적인 100자 × 5줄 본문으로 따로 테스트했다.
- 원본과 다른 매개변수(80/20, 40/10)로도 같은 결과인지 원본 모듈과 직접 비교해 확인했다 (개발 중 1회, 저장소에는 원본 import 없음).
- overlap 은 **글자(코드 포인트) 단위** `current[-50:]`. Java/JS 는 UTF-16 단위지만 샘플은 BMP 한글이라 결과가 같다 (이모지가 섞이면 달라질 수 있다).

### 7. 기동 시 자동 등록은 안 한다

lifespan 은 **테이블만** 만든다. 샘플 등록을 기동에 넣으면 임베딩 서버가 꺼져 있을 때 앱이 안 뜬다 (또는 첫 기동이 84초). 등록은 `POST /documents/sample` 로 명시적으로 — 운영에서도 문서 적재는 배치/관리 작업이지 요청 처리 경로가 아니다.

## 실행 & 확인

```bash
ollama pull bge-m3                                            # 임베딩 모델 (1024차원)
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092
curl -s -X POST localhost:8092/documents/sample               # 샘플 4개 등록 (다시 보내면 교체)
curl -s localhost:8092/documents
curl -s -X POST localhost:8092/documents -H 'Content-Type: application/json' \
  -d '{"title":"자주 묻는 질문","accessRole":"agent","sourceUri":"faq/payment","body":"## 결제 수단\n카드, 계좌이체를 지원합니다."}'
docker exec ai-basic-postgres psql -U ai -d ai_basic -c \
  "SELECT count(*), min(vector_dims(embedding)), max(vector_dims(embedding)), string_agg(DISTINCT embedding_model, ',') FROM support_py.document_chunk"
python -m scripts.step06_peek_search "비밀번호를 바꿨는데 로그인이 안 돼요"     # top3 (step07 예고)
EMBEDDING_BASE_URL=http://localhost:1/v1 uvicorn app.main:app --port 8092   # 임베딩 서버 다운 흉내 → 503
python -m pytest
```

## 실제로 돌려본 결과 (2026-12-03)

Ollama bge-m3, PC 부하 매우 높음 (load average 약 450).

| 확인 | 결과 |
| --- | --- |
| 기동 | ✅ 테이블·인덱스 생성 (`document_chunk_embedding_hnsw`, `document_chunk_content_tsv`), 샘플 자동 등록 없음 |
| `POST /documents/sample` (1회째) | ✅ 200, 4문서: 계정 및 보안 안내 4 / 보상 및 예외 처리 기준 (내부) 3 (admin) / 환불 및 반품 규정 5 / 배송 안내 5 = **17조각**. 전체 92.5초 — 첫 문서 임베딩이 **84.7초** (bge-m3 모델 로딩), 나머지 문서는 1.3~1.6초 |
| `POST /documents/sample` (2회째, 재등록) | ✅ 4.6초. id 1~4 → 5~8 로 **교체**, 조각은 여전히 17 (중복 없음) |
| DB | ✅ `count = 17`, `vector_dims(embedding)` min = max = **1024**, `embedding_model = bge-m3`, 문서 4건 |
| `POST /documents` 같은 `sourceUri` 두 번 | ✅ 201 두 번 (id 9 → 10), DB 에는 1건·조각 2개 |
| `accessRole: "guest"` / `body: "   "` | ✅ 400 `application/problem+json` ("accessRole 은 agent 또는 admin 이어야 합니다." / "body 는 비어 있을 수 없습니다.") |
| `EMBEDDING_BASE_URL=http://localhost:1/v1` 로 `POST /documents/sample`, `POST /documents` | ✅ **503** `{"...","stage":"embedding"}` (1.5초 — 연결 거부라 5초 타임아웃까지 안 감). 등록돼 있던 4문서 17조각(id 5~8) **그대로** |
| `python -m pytest` | ✅ 54개 (기존 33 + step06 21) |

### step07 예고: 질문 임베딩 → 코사인 거리 top3 (`scripts/step06_peek_search.py`)

| 질문 | 1 | 2 | 3 |
| --- | --- | --- | --- |
| 비밀번호를 바꿨는데 로그인이 안 돼요 | 0.3545 [계정 및 보안 안내 > 1. 비밀번호 재설정] | 0.3827 [계정 및 보안 안내 > 2. 계정 잠금] | 0.4542 [계정 및 보안 안내 > 3. 개인정보 변경] |
| 환불은 언제 들어오나요? | 0.2515 [환불 및 반품 규정 > 1. 환불 신청 기간] | 0.2563 [환불 및 반품 규정 > 4. 환불 처리 기간] | 0.2965 [**보상 및 예외 처리 기준 (내부)** > 2. 환불 기간 예외] (**admin**) |

- 로그인 질문은 step04 에서 초안이 놓쳤던 "비밀번호 찾기" 섹션이 1위 → step07 에서 이 조각을 근거로 넘기면 된다.
- 두 번째 질문 3위에 **내부 문서(admin)** 가 올라왔다. 권한 필터 없이 거리만 보면 상담원(agent)에게 내부 보상 기준이 새어 나간다 → step07 은 `WHERE d.access_role = ANY(...)` 를 **검색 SQL** 에 넣는다 (프롬프트로 "내부 문서는 쓰지 마" 가 아니라).

## 실습 과제

- [ ] 연습장(`python/practice`) step06: 청커 (`python -m pytest tests/test_step06_chunker.py` 초록 7개)
- [ ] `max_chars=100, overlap=30` 으로 샘플을 다시 등록하면 조각이 몇 개가 되나? top3 가 바뀌나? (`DocumentService(..., max_chars=100, overlap=30)`)
- [ ] `EMBEDDING_DIMS=768` 로 띄우고 등록 → 500 + `stage: "embedding"` 인지, DB 가 그대로인지 확인
- [ ] 같은 샘플을 Spring(:8090)·Node(:8091)·Python(:8092) 에서 등록 → 세 스키마의 조각 `content` 가 글자까지 같은가? (`SELECT md5(string_agg(content, '|' ORDER BY ...))`)
- [ ] 문서가 많아지면 `register_samples` 를 문서마다 순서대로 부르는 대신 어떻게 나눌까? (임베딩 배치 크기, 실패한 문서만 재시도)

## 다음

→ [Step 07](step07-rag-draft.md). 문서 검색 기반 초안 + 출처 (질문 임베딩 → 권한 필터가 들어간 검색 SQL → 초안, 출처는 백엔드가 붙임)
