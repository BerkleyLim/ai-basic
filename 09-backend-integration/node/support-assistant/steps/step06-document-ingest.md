# Step 06 (Node). FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)

> 목표: 상담원이 참고할 **FAQ·규정 문서를 조각내고(청킹), 벡터로 바꿔(임베딩), PostgreSQL + pgvector 에 넣는다.** 검색·초안은 다음 step07. 이번 step 은 "넣기" 만.
> 선행: [step05](step05-mcp-server.md), Python [04 RAG](../../../../04-rag/README.md) (`chunker.py`, `02_ingest.py`, `schema.sql` — 알고리즘 원본), [08 DESIGN.md](../../../../08-integration/DESIGN.md) (임베딩 행, "옮길 때 꼭 지킬 것" 5)
> 같은 내용 Spring 판: [step06](../../../spring/support-assistant/steps/step06-document-ingest.md) (JdbcTemplate + `?::vector`)
> 실습: [연습장(`node/practice`) step06](../../practice/README.md) (`chunker`, 테스트 6개)

> 📌 노트 인용 — [문서 등록은 별도](../../../../docs/notes/rag-support-assistant.md#문서-등록은-별도)
>
> - 등록 시 본문을 조각으로 나누고 임베딩을 만들어 `rag.chunks` 에 저장
> - 이후 질문이 들어오면 **질문만 임베딩**해서 이미 저장해 둔 문서 조각과 비교
>
> → 이 앱에서는 `rag.chunks` 대신 앱 스키마 안의 `support_node.document_chunk`. 등록은 상담원 요청과 **따로** (관리자가 미리 `POST /documents`).

새 용어 한 줄씩:

- **청킹(chunking)** = 긴 문서를 검색 단위의 짧은 조각으로 자르기. 조각이 짧을수록 질문과 "뜻이 가까운지" 비교가 정확해진다.
- **임베딩(embedding)** = 문장 → 숫자 1024개(벡터). 뜻이 비슷한 문장은 벡터 방향도 비슷하다. 모델은 bge-m3 (한국어 지원, Ollama 로 로컬 실행).
- **pgvector** = PostgreSQL 확장. `vector(1024)` 컬럼 타입과 거리 연산자(`<=>` 코사인 거리)를 준다. 벡터 DB 를 따로 두지 않고 기존 DB 에.
- **HNSW 인덱스** = 벡터용 "근사 최근접" 인덱스. B-Tree 가 `=`/`<` 를 빠르게 하듯 `ORDER BY embedding <=> 질문` 을 빠르게.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    ADMIN["관리자<br/>POST /documents<br/>POST /documents/sample"] --> R["documentRouter<br/>(zod 검증)"]
    R --> S["DocumentService.ingest"]
    S -- "1. 메모리" --> C["chunkDocument<br/>(순수 함수, = chunker.py)"]
    S -- "2. 트랜잭션 밖" --> E{{"EmbeddingClient<br/>POST /v1/embeddings<br/>Ollama bge-m3"}}
    S -- "3. 짧은 트랜잭션" --> DB[("support_node.document<br/>support_node.document_chunk<br/>vector(1024) + hnsw")]
    DB -. "step07: 질문 임베딩 → 검색 → 초안 + 출처" .-> NEXT["POST /assistant/.../draft"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#fff3cd,stroke:#ffc107,color:#000
    class R,S,C,E,DB done
    class NEXT todo
```

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class documentRouter_ts {
        <<express.Router /documents>>
        GET / : 목록
        POST / : 등록 (201)
        POST /sample : 샘플 4개
    }
    class DocumentService {
        +ingest(doc) DocumentSummary
        +ingestSamples() DocumentSummary[]
        +list() DocumentSummary[]
    }
    class chunker_ts {
        +parseMarkdown(fileName, text) SourceDocument
        +splitSections(body)
        +splitLong(text, maxChars, overlap)
        +chunkDocument(doc) Chunk[]
    }
    class EmbeddingClient {
        <<interface>>
        +model
        +dims
        +embed(texts) number[][]
    }
    class OpenAiCompatibleEmbeddingClient {
        -dispatcher : undici Agent
    }
    class DocumentRepository {
        +findAll()
        +replace(client, doc, chunks, vectors, model)
    }
    documentRouter_ts --> DocumentService
    DocumentService --> chunker_ts
    DocumentService --> EmbeddingClient
    DocumentService --> DocumentRepository
    OpenAiCompatibleEmbeddingClient ..|> EmbeddingClient
```

의존 방향: `rag → ai(EmbeddingClient)`. **`rag` 는 `ticket`·`assistant` 를 모른다** (step07 에서 `assistant → rag`).

## 흐름

```
POST /documents {"title":"교환 안내","accessRole":"agent","sourceUri":"manual/exchange.md","body":"## 1. 교환 기간\n..."}
  documentRouter: CreateDocumentRequest.parse → 실패면 ZodError → 400
  DocumentService.ingest
    1. chunkDocument(doc)                       → 조각 2개 ([교환 안내 > 1. 교환 기간]\n...)
    2. embeddingClient.embed([조각 2개])          → POST :11434/v1/embeddings {"model":"bge-m3","input":[...]}  ← 1024 × 2
       (차원 ≠ 1024 → EmbeddingDimensionError 502 / 연결 실패 → EmbeddingUnavailableError 503, DB 는 안 건드림)
    3. withTransaction: DELETE document WHERE source_uri=... (조각은 CASCADE)
                        INSERT document → INSERT document_chunk × 2 (embedding = '[0.01,...]'::vector)
  ← 201 {"id":9,"title":"교환 안내","accessRole":"agent","chunkCount":2,"embeddingModel":"bge-m3"}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `docs/*.md` (4개) | 샘플 문서. `04-rag/sample_docs` 를 **복사** (front matter 포함 그대로. `internal_compensation.md` 는 `access_role: admin`) → 앱이 저장소의 다른 폴더에 기대지 않는다 | `src/main/resources/docs/` |
| `src/rag/chunker.ts` | 청커 (순수 함수). `chunker.py` 와 글자까지 같은 결과 | `Chunker` |
| `src/rag/sampleDocs.ts` | `docs/*.md` 읽기 (파일 이름순 = Python `sorted(glob)`) | `ClassPathResource` / `ResourcePatternResolver` |
| `src/ai/embeddingClient.ts` | `EmbeddingClient` 인터페이스 (`model`, `dims`, `embed(texts)`) | `EmbeddingClient` 인터페이스 |
| `src/ai/local/openAiCompatibleEmbeddingClient.ts` | `POST {baseUrl}/embeddings`, undici `Agent` 타임아웃, 개수·**차원 검사** | `OpenAiCompatibleEmbeddingClient` (`RestClient`) |
| `src/ai/errors.ts` | `EmbeddingUnavailableError`(503), `EmbeddingServerError`(502), `EmbeddingDimensionError`(502, ServerError 의 하위) | `EmbeddingUnavailableException` 등 |
| `src/ai/index.ts` | `createEmbeddingClient(config.embedding)` | `@Bean` |
| `src/config.ts` | `embedding: { baseUrl, apiKey, model, dims, timeoutMs }` ← `EMBEDDING_*` 환경 변수 | `application.yml` `ai.embedding.*` |
| `src/rag/documentRepository.ts` | `initDocumentSchema` (extension, 테이블 2개, 인덱스 2개), `findAll`, `replace` | `schema.sql` + `JdbcTemplate` |
| `src/rag/documentService.ts` | 청킹 → 임베딩(트랜잭션 밖) → 짧은 트랜잭션 | `DocumentService` |
| `src/rag/document.ts`, `documentRouter.ts` | zod 요청 검증, `GET/POST /documents`, `POST /documents/sample` | `DocumentController` + DTO |
| `src/common/errorHandler.ts` | 임베딩 에러 → 503/502 + `stage: "embedding"` | `@RestControllerAdvice` |
| `src/app.ts`, `src/server.ts` | `createApp(pool, llmClient, embeddingClient, today?)`, 기동 때 `initDocumentSchema` (**문서는 안 넣음**) | 자동 구성 |
| `scripts/peekSearch.ts` | 확인용: 질문 임베딩 → 코사인 거리 top3 (검색 API 아님, step07 예고) | — |
| `test/chunker.test.ts` 외 3개 + `test/fixtures/python-chunks.json` | 청커 6 · 임베딩 클라이언트 5 · 서비스 순서 3 · API 3 = 17개 | JUnit |

의존성 추가 없음 (`pg` 에 vector 타입 지원 패키지를 붙이지 않고 문자열 + `::vector`).

## 핵심 포인트

### 1. 청커는 Python 과 "글자까지 같게" — 테스트가 그 증거

검색 품질(04 에서 잰 값)을 그대로 가져오려면 조각이 같아야 한다. `test/fixtures/python-chunks.json` 은 `04-rag/chunker.py` 로 샘플 4개를 실제로 자른 결과이고, 테스트가 17조각 전부를 `toEqual` 로 비교한다. 옮기며 걸리는 곳:

| Python | TS 에서 주의 |
| --- | --- |
| `text.splitlines()` | `'a\n'.split('\n')` 은 `['a', '']` — **끝에 빈 문자열이 하나 더**. `splitLines()` 로 흉내 |
| `re.S` 의 `.` | JS `.` 은 줄바꿈을 못 넘는다 → `[\s\S]` |
| `line.partition(':')` | `indexOf(':')` 로 **첫** 콜론만 (`title: A: B` 의 값은 `A: B`) |
| `current[-overlap:]` | `current.slice(-overlap)` (길이보다 크면 전체) |
| `len()` = 코드 포인트 | `length` = UTF-16 단위. 한글은 같다. 이모지가 들어가면 maxChars·overlap 자르는 위치가 달라질 수 있다 |

> 샘플 4개는 섹션이 모두 300자 이하(최대 161자)라 **overlap 이 실제로 쓰이지 않는다**. 그래서 overlap 은 짧은 maxChars(30)·overlap(5) 로 만든 입력을 Python 에 돌려 얻은 값으로 따로 테스트한다.

### 2. 임베딩은 트랜잭션 밖, 쓰기는 짧은 트랜잭션 하나 (= step01 원칙)

```ts
const chunks = chunkDocument(doc);                                    // 1. 메모리
const vectors = await this.embeddingClient.embed(chunks.map(c => c.content)); // 2. 외부 호출 (부하 때 17초 실측)
return withTransaction(this.pool, (client) =>                         // 3. 커넥션 하나 빌려 BEGIN~COMMIT
  this.repository.replace(client, doc, chunks, vectors, this.embeddingClient.model));
```

- 임베딩이 끝나기 전에는 **커넥션을 빌리지도 않는다**. 테스트가 가짜 pool 의 호출 순서로 확인: `embed 2 → connect → BEGIN → replace → COMMIT → release`. 임베딩 실패면 `['embed 2']` 에서 끝.
- 재등록 = 같은 `source_uri` 를 **지우고 다시 넣기** (조각은 `ON DELETE CASCADE`). 한 트랜잭션이라 중간에 실패하면 이전 버전이 그대로 남는다 → 반쯤 들어간 문서가 검색되는 일이 없다. 대신 **문서 id 가 바뀐다** (실측: 1~4 → 5~8). step07 출처는 id 가 아니라 `source_uri`·제목으로 보여 주는 게 안전하다.

### 3. vector 타입은 문자열 + `$1::vector`

`pg` 드라이버는 pgvector 타입을 모른다. `number[]` 를 그대로 넘기면 pg 가 PostgreSQL 배열 문자열 `{0.1,0.2}` 로 바꾸고, 이건 `invalid input syntax for type vector` 로 실패한다 (psql 로 확인). `toPgVector(v)` = `'[0.01,-0.02,...]'` 문자열을 만들고 SQL 에서 `$5::vector` 로 캐스팅 (= Python 04 의 `to_pgvector`, Spring 의 `?::vector`). 읽을 때도 문자열로 온다 (step07 에서 거리만 받으면 되니 파서는 안 붙였다). JS 가 아주 작은 수를 `1e-7` 로 써도 pgvector 는 받는다 (확인).

### 4. 차원 검사는 클라이언트에서 "즉시"

`EMBEDDING_MODEL` 을 768차원 모델로 바꾸면 INSERT 에서 `expected 1024 dimensions, not 768` 으로 터진다. 그 전에, 원인이 보이는 메시지로 멈춘다:

```
임베딩 차원 불일치: 설정 768, 응답 1024 (model=bge-m3). 모델을 바꿨다면 EMBEDDING_DIMS 와 테이블 vector(N) 도 같이 바꾸고 문서를 재등록해야 합니다.
```

`embedding_model` 컬럼도 같은 이유 — 모델을 바꾸면 "이 모델이 아닌 조각" 이 재등록 대상이다 (질문과 문서는 **같은 모델**의 벡터여야 비교가 된다).

### 5. 임베딩 장애 = 503 + `stage: "embedding"`

DESIGN "의존성 장애는 503 + 어느 단계인지". LLM 이 아니라 **임베딩**이 문제라는 걸 응답만 보고 안다. 연결은 5초, 응답은 120초 (LLM 클라이언트와 같은 undici `Agent`, 내장 fetch 의 300초 고정 함정 피하기). 기동 때 샘플을 자동 등록하지 않는 것도 같은 이유 — 임베딩 서버가 꺼져 있어도 문의 CRUD 는 떠야 한다.

## 실행 & 확인

```bash
ollama pull bge-m3
cd 09-backend-integration/node/support-assistant && npm start

curl -s -X POST localhost:8091/documents/sample          # 샘플 4개 (재등록 = 교체)
curl -s localhost:8091/documents
curl -s -X POST localhost:8091/documents -H 'Content-Type: application/json' \
  -d '{"title":"교환 안내","accessRole":"agent","sourceUri":"manual/exchange.md","body":"## 1. 교환 기간\n수령 후 7일 이내"}'

# DB 에서 확인
docker exec ai-basic-postgres psql -U ai -d ai_basic -c \
  "SELECT d.title, count(*), min(vector_dims(c.embedding)), max(c.embedding_model)
     FROM support_node.document d JOIN support_node.document_chunk c ON c.document_id = d.id GROUP BY d.title"

# step07 예고: 질문 하나로 top3
npx tsx scripts/peekSearch.ts "비밀번호를 바꿨는데 로그인이 안 돼요"

# 임베딩 서버 다운 흉내
EMBEDDING_BASE_URL=http://127.0.0.1:59999/v1 npm start   # → POST /documents/sample 503
npx vitest run test/chunker.test.ts test/openAiCompatibleEmbeddingClient.test.ts test/documentService.test.ts test/documentRouter.test.ts
```

## 실제로 돌려본 결과 (2026-12-03)

Ollama bge-m3 (localhost:11434), PostgreSQL pgvector pg17 (:5433). PC 부하 load average 약 400 상태.

| 확인 | 결과 |
| --- | --- |
| `npx tsc --noEmit` / `npx vitest run` | ✅ 오류 0 / ✅ 10파일 43개 통과 (이번 step 17개) |
| `POST /documents/sample` (1회째) | ✅ 200, 4문서 4·3·5·5 = **17조각**, `embeddingModel: "bge-m3"`. 24.4초 — 첫 문서 임베딩 17.8초 (모델 로딩), 나머지 1.3~2.2초 |
| 같은 요청 2회째 (재등록) | ✅ 5.6초. id 1~4 → **5~8** 로 교체, 문서 4개·조각 17개 그대로 (중복 없음) |
| DB `vector_dims(embedding)` | ✅ 17조각 모두 **1024**, `embedding_model = bge-m3`, 인덱스 `document_chunk_embedding_hnsw`·`document_chunk_content_tsv` 생성, `content_tsv` 자동 계산됨 |
| `POST /documents` (교환 안내) | ✅ 201 `{"id":9,"title":"교환 안내","accessRole":"agent","chunkCount":2,"embeddingModel":"bge-m3"}` |
| 검증 | `accessRole: "customer"` + 빈 body → 400 (`errors` 에 `accessRole`, `body` 둘 다) · `"# 제목만"` (섹션 없음) → 400 "등록할 본문이 없습니다" |
| 임베딩 서버 다운 (`EMBEDDING_BASE_URL=http://127.0.0.1:59999/v1`) | ✅ **503** `{"detail":"임베딩 서버에 연결할 수 없습니다...","stage":"embedding"}`, 로그 `ECONNREFUSED`. 그동안 `GET /tickets` 200, 이전 문서 그대로 |
| 차원 불일치 (`EMBEDDING_DIMS=768`) | ✅ **502** + `stage: "embedding"`, 로그 "설정 768, 응답 1024". DB 그대로 |

**top3 (step07 예고)** — 질문 "비밀번호를 바꿨는데 로그인이 안 돼요" 를 같은 bge-m3 로 임베딩 → `ORDER BY embedding <=> 질문 LIMIT 3` (`scripts/peekSearch.ts`):

| 순위 | 문서 | 섹션 | 코사인 거리 |
| --- | --- | --- | --- |
| 1 | 계정 및 보안 안내 (agent) | 1. 비밀번호 재설정 | 0.3545 |
| 2 | 계정 및 보안 안내 (agent) | 2. 계정 잠금 | 0.3827 |
| 3 | 계정 및 보안 안내 (agent) | 3. 개인정보 변경 | 0.4542 |

→ 의미 검색만으로도 맞는 문서가 나온다. 하지만 아직 **권한 필터가 없다** — 질문이 "배송 지연 보상" 이면 내부 문서(admin)도 섞여 나올 수 있다. step07 에서 검색 SQL 의 `WHERE access_role = 'agent'` 로 막는다.

**발견한 것**

- 처음에 다운 흉내를 `http://127.0.0.1:1/v1` 로 했더니 503 은 났지만 로그 원인이 `ECONNREFUSED` 가 아니라 **`bad port`** 였다. 포트 1 은 fetch 표준의 "막힌 포트" 목록이라 undici 가 **연결을 시도하지도 않고** 거절한다. 결과(503)는 같아도 "진짜 서버가 꺼진 상황" 을 흉내 낸 게 아니다 → 실제 빈 포트(59999)로 다시 확인했고, 단위 테스트도 빈 포트를 얻어 닫은 뒤 쓰도록 바꿨다 (`ECONNREFUSED` 를 메시지로 확인). step01 의 LLM 클라이언트 테스트 `127.0.0.1:1` 도 같은 상황이다 (통과는 하지만 연결 거부가 아니라 막힌 포트를 시험하는 중).
- 첫 임베딩 17.8초는 Ollama 가 bge-m3 를 메모리에 올리는 시간 (이후 1~2초). 기본 120초 응답 타임아웃이면 부하 상황에서도 여유가 있다. 연결 타임아웃(5초)과 섞지 않은 이유.

## 실습 과제

- [ ] [연습장 step06](../../practice/README.md): `chunker` TODO 4개 → 테스트 6개 초록
- [ ] `maxChars` 를 100 으로 줄여 샘플을 다시 등록하고 조각 수와 top3 거리 변화를 비교 (overlap 이 실제로 쓰인다)
- [ ] `DELETE /documents/:id` 추가 (조각은 CASCADE 로 같이 지워지는지 SQL 로 확인)
- [ ] 문서 4개를 한 번의 `embed()` 로 묶어 보고 시간 비교 (지금은 문서마다 한 번 = Python 02_ingest 와 같음)
- [ ] 기동 시 "설정 dims ≠ 테이블 컬럼 차원" 이면 바로 종료하는 검사 (`SELECT atttypmod FROM pg_attribute ...`)

## 다음

→ [Step 07. 문서 검색 기반 초안 + 출처](step07-rag-draft.md) — 질문 임베딩 → 하이브리드 검색(권한은 SQL WHERE) → `<documents>` 로 초안 → 출처는 백엔드가
