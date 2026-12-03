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
| 04~09 | 주문 조회 워크플로, MCP, 문서 등록, RAG, 평가, 운영 | | | 📝 |

## 실행

```bash
# 0. 저장소 루트: DB (PostgreSQL :5433) + 자체 LLM (Ollama :11434, qwen2.5:7b)
docker compose up -d --wait
ollama pull qwen2.5:7b

# 1. 완성본
cd 09-backend-integration/node/support-assistant
npm install
npm run dev                     # http://localhost:8091 (tsx watch: 저장하면 재시작)
npm test                        # vitest (LLM·DB 없이)
npm run typecheck               # tsc --noEmit

# 2. 연습장
cd ../practice
npm install
npx vitest run test/step02      # 처음엔 빨간불이 정상
```

- Node **20.19 이상** (vitest 4 요구). 확인한 버전: Node 20.20.1, npm 10.8.2.
- 환경 변수 (모두 선택, 기본값 있음): `PORT=8091`, `DATABASE_URL=postgres://ai:ai@localhost:5433/ai_basic`, `LOCAL_LLM_BASE_URL=http://localhost:11434/v1`, `LOCAL_LLM_MODEL=qwen2.5:7b`, `LOCAL_LLM_TIMEOUT_MS=120000`, `LOCAL_LLM_API_KEY` (vLLM `--api-key` 일 때만)
- `.env` 는 읽지 않는다. 운영(vLLM)으로 바꿀 때는 `LOCAL_LLM_BASE_URL=http://<gpu-server>:8000/v1` 만 바꾼다.
- DB 는 Spring 과 같은 `ai_basic` 이지만 **스키마를 `support_node` 로 분리** → 두 앱을 동시에 띄워도 데이터가 섞이지 않는다. 시작할 때 테이블이 없으면 만들고 샘플 문의 3건을 넣는다.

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

## 구조 (완성본)

```
support-assistant/src/
├── server.ts, app.ts, config.ts, log.ts
├── db/pool.ts            풀, withTransaction
├── common/               에러 클래스, 에러 미들웨어, 경로 변수 검사
├── ticket/               기존 서비스 (step00) — AI 를 모른다
├── ai/                   LlmClient 인터페이스, 에러, local/ (OpenAI 호환 클라이언트, SSE 파서)
└── assistant/            AI 기능 (step01~) — ticket 옆에 붙인다
    └── classify/         step03 분류 (옆 테이블 support_node.ticket_classification)
```

의존 방향은 Spring 과 같다: `assistant → ticket`, `assistant → ai`. **`ticket` 은 `assistant` 를 모른다.**

## Spring 과 다른 점 (의도한 것)

- **Claude 비교용 구현체 없음.** `AI_PROVIDER=local` 만 지원 (`ai/index.ts` 에 추가할 자리만). 자체 LLM 기준 저장소라서.
- **스트리밍 중 연결이 끊기면 LLM 호출도 취소한다.** Spring 판은 생성이 끝까지 간다 (step02 실습 과제로 남겨 둠). Node 는 `AbortController` 하나로 자연스럽게 전파된다.
- **스트리밍 타임아웃은 "조각 사이 최대 대기"** (idle). 전체 시간에 걸면 긴 답변이 중간에 잘린다.
- 시간은 `TIMESTAMPTZ` → JSON 에 `...Z` (UTC). Spring 은 `LocalDateTime` (시간대 없음).
- 분류 저장은 `INSERT ... ON CONFLICT DO UPDATE` 한 문장 (Spring 은 조회 후 save).
