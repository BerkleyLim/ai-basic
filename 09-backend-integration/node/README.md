# 09 · Node.js + TypeScript

> 설계: [08 DESIGN.md](../../08-integration/DESIGN.md) · step 번호: [09 README](../README.md#step-번호-세-언어-공통) · 같은 기능의 Spring 판: [spring/support-assistant](../spring/support-assistant/README.md)

**Spring 완성본과 같은 서비스, 같은 API, 같은 step 번호를 Node.js + TypeScript 로.** NestJS 는 쓰지 않는다 → 얇은 웹 프레임워크 Express 위에 직접 조립한다 (Spring 컨테이너가 해 주던 일을 손으로 해 보면 무엇을 해 주던 건지 보인다).

| 폴더 | 내용 |
| --- | --- |
| [`support-assistant/`](support-assistant/) | 완성본 (포트 **8091**, DB 스키마 `support_node`) · step 문서 `steps/stepNN-*.md` |
| [`practice/`](practice/) | 연습장: `src/stepNN/` 의 `TODO` 를 채워 `test/stepNN/` 을 초록으로, 정답 `solutions/` (채점·타입 검사 대상 아님) |

## 진행 상황

| step | 붙이는 기능 | Node 에서 새로 보는 것 | 연습장 | 상태 |
| --- | --- | --- | --- | --- |
| [00](support-assistant/steps/step00-base-service.md) | 기존 서비스: 문의 CRUD (AI 없음) | Express 5, zod 검증, `pg` 풀, 에러 미들웨어 | | ✅ |
| [01](support-assistant/steps/step01-llm-draft.md) | LLM 답변 초안 + LLM 교체 구조 (01·01b 합본) | `LlmClient` 인터페이스, `fetch` + undici `Agent` 타임아웃 (내장 fetch 300초 함정), 에러 → 503/502/422 | | ✅ |
| [02](support-assistant/steps/step02-sse-streaming.md) | 초안 스트리밍 (SSE, TTFT) | `ReadableStream` + `TextDecoder` 줄 자르기, 이벤트 루프, 연결 끊김 → LLM 취소 | step02 `SseChunkParser` (6개) | ✅ |
| [03](support-assistant/steps/step03-classification.md) | 문의 자동 분류 (JSON 스키마 → 검증 → 옆 테이블) | `as const` 유니온 = enum, `withTransaction` = `TransactionTemplate` | step03 `ClassificationParser` (5개) | ✅ |
| [04](support-assistant/steps/step04-order-facts.md) | 주문 조회 워크플로 + 업무 규칙은 코드 (`orderFacts`) | DATE 를 문자열로 (pg 기본값이면 하루 밀림 실측), 오늘 날짜 = 함수 주입, `Record<Status, …>` 완전성 검사 | step04 `orderFacts` (5개) | ✅ |
| [05](support-assistant/steps/step05-mcp-server.md) | 조회 기능을 MCP 서버로 (`POST /mcp`, 툴 4개, 조회 전용) | `@modelcontextprotocol/sdk` 1.32.2 `registerTool` + zod 스키마, stateless Streamable HTTP, Host 헤더 검사 | | ✅ |
| [06](support-assistant/steps/step06-document-ingest.md) | FAQ·규정 문서 등록 (청킹 → 임베딩 bge-m3 → pgvector, `POST /documents`, `/documents/sample`) | `EmbeddingClient` + undici 타임아웃, vector = `'[...]'` 문자열 `$1::vector` (의존성 추가 없음), 임베딩은 트랜잭션 밖, 503 + `stage` | step06 `chunker` (6개) | ✅ |
| [07](support-assistant/steps/step07-rag-draft.md) | 문서 검색 기반 초안 + 출처 (하이브리드 검색 RRF, 권한은 SQL WHERE, 출처는 백엔드가, `GET /documents/search`) | `pg` 배열 바인딩 `ANY($2::text[])`·tsquery `$1`, `Searcher` 인터페이스로 가짜 주입, `Map` + 안정 정렬 = Python dict 순서, 실제 DB 통합 테스트(없으면 skip) | step07 `rrfFuse` (6개) | ✅ |
| [08](support-assistant/steps/step08-eval-guardrail.md) | 평가셋 + 가드레일 (입력 가림·인젝션 표시, 관련성 문턱 0.55, 출력 6규칙 → `needsReview`, `npm run eval` HTTP 실행기) | 06 정규식을 JS 로 (`\b`·`\w` 가 ASCII 기준, `g` 플래그 `lastIndex` 함정), `Omit<DraftResponse, ...>` 로 done 모양 고정, `node:util` `parseArgs` | step08 `checkOutput` (8개) | ✅ |
| [09](support-assistant/steps/step09-ops.md) | 운영: 지표(`GET /metrics`, 08 과 같은 이름·라벨·버킷, 라벨 0 초기화) + 헬스체크(`/health/live` ≠ `/health/ready`: DB·LLM·임베딩 실제 확인) + 구조화 로그(JSON 한 줄, 본문 없음) + Docker (멀티 스테이지, non-root) | `prom-client` 앱별 `Registry` (전역 레지스트리 함정), `AbortSignal.timeout` + `Promise.allSettled` 병렬 검사, esbuild 번들 → `node dist/server.js` | step09 `outcomeOf` (7개) | ✅ |

## 실행

```bash
# 0. 저장소 루트: DB (PostgreSQL :5433) + 자체 LLM (Ollama :11434, qwen2.5:7b)
docker compose up -d --wait
ollama pull qwen2.5:7b
ollama pull bge-m3              # step06 임베딩

# 1. 완성본
cd 09-backend-integration/node/support-assistant
npm install
npm run dev                     # http://localhost:8091 (tsx watch: 저장하면 재시작), MCP: POST /mcp
npm test                        # vitest (LLM·DB 없이)
npm run eval                    # step08 평가셋 (앱이 떠 있어야 함, LLM 사용, 오래 걸림)
npm run typecheck               # tsc --noEmit
curl localhost:8091/health/ready  # step09: DB·LLM·임베딩 확인 (하나라도 down → 503). /health/live = 프로세스만
curl localhost:8091/metrics       # step09: Prometheus 지표

# 1-1. Docker (step09, 빌드 컨텍스트 = support-assistant 폴더)
docker build -t support-assistant-node:0.9 .
docker run --rm -p 8091:8091 \
  -e DATABASE_URL=postgres://ai:ai@host.docker.internal:5433/ai_basic \
  -e LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
  -e EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1 \
  support-assistant-node:0.9

# 2. 연습장
cd ../practice
npm install
npx vitest run test/step02      # 처음엔 빨간불이 정상
```

- Node **20.19 이상** (vitest 4 요구). 확인한 버전: Node 20.20.1, npm 10.8.2.
- 환경 변수 (모두 선택, 기본값 있음): step09: `HEALTH_TIMEOUT_MS=3000` (readiness 검사 하나), `SAMPLE_DOCS_DIR` (Docker 이미지 안 `/app/docs`). step08: `RAG_MIN_SIMILARITY=0.55`, `LOG_LLM_PROMPT=false`, 평가 실행기 `EVAL_BASE_URL=http://localhost:8091`. `PORT=8091`, `DATABASE_URL=postgres://ai:ai@localhost:5433/ai_basic`, `LOCAL_LLM_BASE_URL=http://localhost:11434/v1`, `LOCAL_LLM_MODEL=qwen2.5:7b`, `LOCAL_LLM_TIMEOUT_MS=120000`, `LOCAL_LLM_API_KEY` (vLLM `--api-key` 일 때만), step06: `EMBEDDING_BASE_URL=http://localhost:11434/v1`, `EMBEDDING_MODEL=bge-m3`, `EMBEDDING_DIMS=1024`, `EMBEDDING_TIMEOUT_MS=120000`, `EMBEDDING_API_KEY`
- `.env` 는 읽지 않는다. 운영(vLLM)으로 바꿀 때는 `LOCAL_LLM_BASE_URL=http://<gpu-server>:8000/v1` 만 바꾼다.
- DB 는 Spring 과 같은 `ai_basic` 이지만 **스키마를 `support_node` 로 분리** → 두 앱을 동시에 띄워도 데이터가 섞이지 않는다. 시작할 때 테이블이 없으면 만들고 샘플 문의 3건·주문 3건을 넣는다.

## Spring ↔ Node 대응표

| Spring (support-assistant) | Node (이 폴더) | 한 줄 설명 |
| --- | --- | --- |
| `SupportAssistantApplication.main` | `src/server.ts` | 설정 → 풀 → 테이블 준비 → 앱 → listen |
| 컴포넌트 스캔 + 생성자 주입 | `src/app.ts` `createApp(pool, llmClient)` | 객체 조립을 손으로 (테스트에서 가짜 주입 쉬움) |
| `application.yml` + `@ConfigurationProperties` | `src/config.ts` `loadConfig()` | 환경 변수 + 기본값 |
| `@RestController` | `express.Router()` (`ticketRouter`, `assistantRouter`) | |
| `@Valid` + Bean Validation (`@NotBlank`) | `zod` 스키마 `.parse(req.body)` | 실패 → `ZodError` → 400 |
| `@RestControllerAdvice` + `ProblemDetail` | `common/errorHandler.ts` (인자 4개 미들웨어) | 응답 모양도 ProblemDetail 과 같게 |
| `JpaRepository` / Hibernate `ddl-auto` | `pg` + SQL 직접, `initTicketSchema()` | ORM 없음. `$1` = `?` 바인딩 |
| HikariCP `DataSource` | `pg.Pool` (`db/pool.ts`) | 풀 하나 |
| `@Transactional` / `TransactionTemplate` | `withTransaction(pool, fn)` | 커넥션 하나 빌려 BEGIN~COMMIT |
| `open-in-view: false` | (해당 없음) | 요청이 커넥션을 잡지 않는다. 쿼리마다 빌리고 반납 |
| `RestClient` / JDK `HttpClient` | `undici` 의 `fetch` (Node 내장 fetch 와 같은 API) | SDK 없이 OpenAI 호환 API 호출 |
| connectTimeout 5s / readTimeout 120s | `new Agent({ connect: { timeout: 5_000 }, headersTimeout, bodyTimeout })` | 내장 fetch 는 헤더 대기 300초 고정 → [step01](support-assistant/steps/step01-llm-draft.md) |
| (스트리밍 취소 없음) | `AbortController` → `fetch({ signal })` | 상담원이 끊으면 LLM 생성도 중단 |
| `SseEmitter` + 가상 스레드 | `res.write()` + 이벤트 루프 | 스레드 풀 없이 수천 개 대기 가능 |
| Java `enum` | `as const` 배열 + 유니온 타입 | 배열은 JSON 스키마 `enum` 에 그대로 |
| `Optional<Chunk>` | `Chunk \| null` | |
| `default` 인터페이스 메서드 | 선택 메서드 `stream?()` + `streamOrOnce()` 함수 | TS 인터페이스에는 구현이 없다 |
| JUnit 5 + AssertJ | vitest (`describe` / `it` / `expect`) | |
| `LocalDate` + `ChronoUnit.DAYS.between` | `'YYYY-MM-DD'` 문자열 + `daysBetween` (UTC 자정) | pg DATE 파서를 문자열로 → [step04](support-assistant/steps/step04-order-facts.md) |
| `Clock` Bean | `type Today = () => string` 생성자 주입 | 테스트에서 `() => '2026-12-03'` |
| `@McpTool` + 자동 스캔 | `server.registerTool(name, { inputSchema: zod }, fn)` | 손으로 등록 → [step05](support-assistant/steps/step05-mcp-server.md) |
| `spring.ai.mcp.server.protocol: STREAMABLE` | `app.use('/mcp', mcpRouter(...))` + `StreamableHTTPServerTransport` | 엔드포인트가 코드에 보인다 |
| `Chunker` (step06) | `rag/chunker.ts` 순수 함수 `chunkDocument` | `chunker.py` 와 글자까지 같게 (17조각 fixture 비교) → [step06](support-assistant/steps/step06-document-ingest.md) |
| `src/main/resources/docs/` + `ResourcePatternResolver` | `support-assistant/docs/` + `readdir` (`rag/sampleDocs.ts`) | 샘플 문서 복사본, 파일 이름순 |
| `EmbeddingClient` / `OpenAiCompatibleEmbeddingClient` (`RestClient`) | `ai/embeddingClient.ts` / `ai/local/openAiCompatibleEmbeddingClient.ts` (undici `Agent`) | `POST /v1/embeddings`, 응답 차원 ≠ dims 면 즉시 예외 |
| `EmbeddingUnavailableException` → 503 | `EmbeddingUnavailableError` → 503 + `stage: "embedding"` (`errorHandler`) | 차원 불일치·4xx → `EmbeddingServerError` 502 |
| `schema.sql` (+ ddl-auto 와 충돌 없게) | `initDocumentSchema()` (`CREATE ... IF NOT EXISTS`) | extension, 테이블 2개, hnsw + gin |
| `JdbcTemplate.update("... ?::vector", "[0.1,...]")` | `client.query('... $5::vector', [toPgVector(v)])` | 둘 다 문자열 캐스팅, 의존성 추가 없음 |
| `@Transactional` 짧은 쓰기 (임베딩은 밖) | `withTransaction(pool, client => repository.replace(...))` | 같은 `source_uri` 삭제 → insert = 재등록은 교체 |
| `DocumentController` | `rag/documentRouter.ts` (`/documents`) | |
| `Retriever` (`JdbcTemplate.query(..., roles)`) | `rag/retriever.ts` `Retriever` (`pool.query(sql, [vector, roles, k])`) | 권한은 `WHERE d.access_role = ANY(...)`, tsquery 도 바인딩 → [step07](support-assistant/steps/step07-rag-draft.md) |
| `LinkedHashMap` + `Comparator` (RRF) | `Map` + `Array.prototype.sort` (안정 정렬) | 동점이면 먼저 들어온 순서 |
| `@RequestHeader("X-User-Role")` (연습용) / 운영은 Spring Security | `req.get('X-User-Role')` → `common/userRole.ts` | 인증 없는 자리표시자. 없으면 agent, 모르는 값은 400 |
| 검색 장애 예외 → `@RestControllerAdvice` 503 | `SearchUnavailableError` → 503 + `stage: "search"` | 같은 임베딩 장애도 등록은 `embedding`, 초안·검색은 `search` |
| `Guardrails` (`Pattern.compile`, step08) | `assistant/guard/guardrails.ts` (정규식 리터럴, 순수 함수) | 06 과 같은 문자열. JS `\b`·`\w`·`\d` 는 ASCII 기준 → [step08](support-assistant/steps/step08-eval-guardrail.md) |
| `record DraftResponse` + 스트림 done 용 DTO | `DraftResponse` + `type DraftDone = Omit<DraftResponse, 'ticketId' \| 'draft'>` | done 모양이 응답과 어긋나지 않게 타입으로 |
| 평가 실행기 (JUnit `@Tag("eval")` 등) | `eval/runEval.ts` (`npm run eval`, tsx) + `eval/grade.ts` | 앱 밖에서 HTTP 로만. `vitest run` 에는 안 들어감 (`*.test.ts` 가 아님) |
| Actuator `/actuator/prometheus` + Micrometer `MeterRegistry` | `GET /metrics` + prom-client `new Registry()` (`ops/metrics.ts`) | 이름·라벨·버킷을 08 과 같게 → 07 알림 규칙 그대로. 앱마다 레지스트리 → [step09](support-assistant/steps/step09-ops.md) |
| Actuator health groups `liveness` / `readiness` | `GET /health/live` / `GET /health/ready` (`ops/opsRouter.ts`, `ops/health.ts`) | readiness 만 의존성을 본다 (재시작 루프 방지) |
| `HealthIndicator` 여러 개 | `HealthChecker.readiness()` = `Promise.allSettled` 로 db·llm·embedding 병렬, 각 3초 | `GET {base}/models` 에 설정 모델이 있나 |
| Logback JSON encoder / MDC | `log.event(level, fields)` → `JSON.stringify` 한 줄 | 본문·PII 없이 숫자·라벨만 |
| `bootJar` + JRE 이미지 | esbuild 번들 `dist/server.js` + `npm ci --omit=dev` + `node:20-slim` (`Dockerfile`) | 실행 이미지에 tsx·TypeScript 없음 |

## 구조 (완성본)

```
support-assistant/src/
├── server.ts, app.ts, config.ts, log.ts
├── db/pool.ts            풀, withTransaction
├── common/               에러 클래스, 에러 미들웨어, 경로 변수 검사, userRole (step07 X-User-Role)
├── ticket/               기존 서비스 (step00) — AI 를 모른다
├── order/                기존 주문 시스템 흉내 (step04, 조회 전용, support_node.customer_order) — AI 를 모른다
├── ai/                   LlmClient·EmbeddingClient(step06) 인터페이스, 에러, local/ (OpenAI 호환 클라이언트, SSE 파서)
├── assistant/            AI 기능 (step01~) — ticket 옆에 붙인다. clock.ts = 오늘 날짜 (step04)
│   ├── classify/         step03 분류 (옆 테이블 support_node.ticket_classification)
│   ├── order/            step04 orderFacts (업무 규칙, 순수 함수)
│   ├── mcp/              step05 MCP 툴 4개 + POST /mcp 라우터
│   └── guard/            step08 가드레일 (maskPii, detectInjection, checkOutput 6규칙, internalOnlyAmounts)
├── ops/                  step09 운영: metrics (prom-client 레지스트리·라벨 0 초기화·outcomeOf), health (readiness 검사), opsRouter (/health/*, /metrics)
└── rag/                  step06 문서 등록: chunker(순수 함수), documentService, documentRepository (support_node.document·document_chunk, pgvector)
                          step07 retriever (벡터·키워드·RRF 하이브리드, 권한 WHERE), GET /documents/search
                          step08 hit.similarity · bestSimilarity (관련성 문턱)
support-assistant/docs/                  step06 샘플 문서 4개 (04-rag/sample_docs 복사본)
support-assistant/scripts/peekSearch.ts  step06 확인용 top3 (검색 API 는 step07)
support-assistant/eval/                  step08 평가셋(eval_set.jsonl 12문항) + grade.ts + runEval.ts (npm run eval), reports/ 는 커밋 안 함
support-assistant/Dockerfile, .dockerignore  step09 멀티 스테이지 이미지 (npm ci → tsc 검사 → esbuild 번들 → slim + non-root)
```

의존 방향은 Spring 과 같다: `assistant → ticket`, `assistant → order`, `assistant → ai`, `assistant → rag` (step07), `rag → ai`. **`ticket`·`order` 는 `assistant` 를 모른다.**

## Spring 과 다른 점 (의도한 것)

- **Claude 비교용 구현체 없음.** `AI_PROVIDER=local` 만 지원 (`ai/index.ts` 에 추가할 자리만). 자체 LLM 기준 저장소라서.
- **스트리밍 중 연결이 끊기면 LLM 호출도 취소한다.** Spring 판은 생성이 끝까지 간다 (step02 실습 과제로 남겨 둠). Node 는 `AbortController` 하나로 자연스럽게 전파된다.
- **스트리밍 타임아웃은 "조각 사이 최대 대기"** (idle). 전체 시간에 걸면 긴 답변이 중간에 잘린다.
- 시간은 `TIMESTAMPTZ` → JSON 에 `...Z` (UTC). Spring 은 `LocalDateTime` (시간대 없음).
- 분류 저장은 `INSERT ... ON CONFLICT DO UPDATE` 한 문장 (Spring 은 조회 후 save).
- 스트리밍 `done` 이벤트에 `orderFacts` 도 보낸다 (step04, Spring 은 model·토큰 수만). step07 부터는 `sources`·`searchQuery`·`internalRefs` 도.
- `/mcp` 는 Host 헤더가 localhost 일 때만 받는다 (step05, DNS rebinding 방어. SDK 기본값과 같음).
- 문서 등록 응답 `POST /documents/sample` 은 문서마다 `sourceUri` 까지 담은 목록 (`GET /documents` 와 같은 모양). 재등록하면 문서 id 가 바뀐다 (삭제 후 insert).
- 배송완료인데 배송완료일이 비어 있으면 Spring 은 NPE, Node 는 "담당자 확인 필요" 문장 (`string | null` 이라 컴파일러가 확인을 강제).
