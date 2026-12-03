# Step 00 (Node). 기존 서비스 — 문의 CRUD (AI 없음)

> 목표: AI 를 붙일 "평범한 백엔드 서비스" 를 Node.js + TypeScript 로 준비한다. API·데이터는 [Spring step00](../../../spring/support-assistant/steps/step00-base-service.md) 과 같다.
> 실무에서 AI 는 빈 프로젝트가 아니라 **이미 돌아가는 서비스**에 붙는다. 그 상황을 재현.

> 📌 노트 인용 — [멀티 스키마 구성](../../../../docs/notes/rag-support-assistant.md#멀티-스키마-구성)
>
> 앱과 DB 연결 하나로 `support.ticket`, `rag.chunks` 를 각각 조회 가능
>
> → 이 step 에서는 문의 테이블만 만든다. Node 판은 Spring 과 같은 DB 를 쓰되 스키마를 **`support_node`** 로 나눴다 (두 앱을 동시에 띄워도 안 섞이게).

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] --> R["ticketRouter<br/>(Express Router)"]
    R --> S["TicketService"] --> RP["TicketRepository<br/>(pg, SQL 직접)"]
    RP --> T[("support_node.ticket")]
    AI["assistant/ · ai/<br/>step01~"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class R,S,RP,T done
    class AI todo
```

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class server_ts {
        loadConfig() → createPool()
        initTicketSchema() · seedTickets()
        createApp() → listen(8091)
    }
    class app_ts {
        createApp(pool, llmClient)
        express.json() → routers → errorHandler
    }
    class ticketRouter {
        GET /tickets
        GET /tickets/:id
        POST /tickets
        POST /tickets/:id/answer
    }
    class TicketService {
        +findAll() Ticket[]
        +get(id) Ticket  없으면 NotFoundError
        +create(req) Ticket
        +answer(id, req) Ticket
    }
    class TicketRepository {
        pg.Pool
        findAll / findById / count / insert / answer
    }
    class ticket_ts {
        Ticket 인터페이스
        CreateTicketRequest (zod)
        AnswerRequest (zod)
    }
    class errorHandler {
        NotFoundError → 404
        ZodError, BadRequestError → 400
        (step01~) 422 / 502 / 503
    }
    server_ts --> app_ts
    app_ts --> ticketRouter
    app_ts --> errorHandler
    ticketRouter --> TicketService --> TicketRepository
    ticketRouter ..> ticket_ts : parse(req.body)
```

## 흐름

```
POST /tickets  {"customerName":" ","title":"t"}
  → express.json()                 본문 JSON 파싱 (깨졌으면 400)
  → CreateTicketRequest.parse()    zod 검증 실패 → ZodError 를 던짐
  → errorHandler                   ZodError → 400 ProblemDetail + 필드별 errors
```

## 추가한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `package.json`, `tsconfig.json` | 의존성 (express 5, pg, zod / tsx, vitest, typescript), 타입 검사 설정 | `build.gradle` |
| `src/server.ts` | 시작점: 설정 → 풀 → 테이블 준비·샘플 → 앱 → listen, 종료 신호 처리 | `SupportAssistantApplication` |
| `src/app.ts` | 객체 조립 + 라우터·미들웨어 등록 | 컴포넌트 스캔, 생성자 주입 |
| `src/config.ts` | 환경 변수 + 기본값 | `application.yml`, `@ConfigurationProperties` |
| `src/db/pool.ts` | `pg.Pool`, BIGINT → number, `withTransaction` | HikariCP, `TransactionTemplate` |
| `src/ticket/ticket.ts` | `Ticket` 타입, zod 요청 스키마 | `Ticket`, `TicketDto` |
| `src/ticket/ticketRepository.ts` | SQL, `initTicketSchema()` | `TicketRepository`, `ddl-auto` |
| `src/ticket/ticketService.ts` | 조회·등록·답변, 없으면 404 | `TicketService` |
| `src/ticket/ticketSeed.ts` | 비어 있을 때 샘플 3건 | `TicketDataInitializer` |
| `src/ticket/ticketRouter.ts` | 4개 API | `TicketController` |
| `src/common/errors.ts`, `errorHandler.ts`, `params.ts` | 에러 클래스, 에러 → ProblemDetail, 경로 변수 검사 | `common/*`, `GlobalExceptionHandler` |

## 핵심 포인트

### 1. Express 5 는 async 에러를 알아서 넘긴다

```ts
router.get('/:id', async (req, res) => {
  res.json(await ticketService.get(parseId(req.params.id)));   // NotFoundError 가 나면?
});
```

Express 4 는 async 핸들러의 예외를 못 잡아서 `try/catch` + `next(err)` 를 매번 써야 했다. **Express 5 는 Promise 가 실패하면 자동으로 에러 미들웨어로 보낸다** → Spring 처럼 "예외를 던지면 `@RestControllerAdvice` 가 받는다" 와 같은 구조가 된다. 에러 미들웨어는 **인자 4개** `(err, req, res, next)` 여야 하고, 라우터 **뒤에** 등록한다.

### 2. zod = Bean Validation

```ts
const notBlank = z.string().refine((s) => s.trim().length > 0, { error: '공백일 수 없습니다' });  // @NotBlank
export const CreateTicketRequest = z.object({ customerName: notBlank, title: notBlank, content: notBlank });
export type CreateTicketRequest = z.infer<typeof CreateTicketRequest>;   // 스키마에서 타입을 뽑는다
```

TypeScript 타입은 **컴파일 때만** 있고 실행 중에는 사라진다. `req.body` 는 실제로 무엇이 올지 모르는 값이라 런타임 검증이 꼭 필요하다. zod 는 검증 규칙 하나에서 타입까지 만들어서 둘이 어긋나지 않는다.

### 3. ORM 없이 `pg` + SQL

- `$1, $2` 바인딩 = `PreparedStatement` 의 `?`. 문자열 이어 붙이기 금지 (SQL 인젝션).
- 컬럼 `customer_name` → 필드 `customerName` 은 `SELECT customer_name AS "customerName"` 별칭으로.
- **함정: `pg` 는 BIGINT 를 문자열로 준다** (`"1"`). JS `number` 는 2^53 까지만 정확해서. 연습용이라 `setTypeParser` 로 number 로 바꿨다.
- 답변 등록은 `UPDATE ... RETURNING` 한 문장 → 문장 하나는 그 자체로 원자적이라 트랜잭션을 따로 열 필요가 없다.

### 4. 커넥션은 쿼리마다 빌리고 반납한다 (`open-in-view` 고민이 없다)

`pool.query()` 는 커넥션을 빌려 쿼리 하나 돌리고 **바로 반납**한다. Spring 의 OSIV 처럼 요청 내내 커넥션을 잡는 장치가 없다. 그래서 step01 에서 "LLM 호출 중 커넥션을 붙잡는" 문제는 `withTransaction` 안에서 LLM 을 부를 때만 생긴다.

### 5. 이벤트 루프 — 스레드 하나로 요청 여럿

Node 는 JS 를 **스레드 하나**(이벤트 루프)에서 돌린다. `await` 에서 DB·네트워크를 기다리는 동안 다른 요청을 처리한다 (Tomcat 의 "요청당 스레드" 와 다름). 그래서 기다리는 일은 많아도 괜찮지만, **CPU 를 오래 쓰는 코드(큰 JSON 반복 처리 등)는 모든 요청을 멈춘다**. LLM 앱은 대부분 "기다리기" 라 잘 맞는다 (step02).

## 실행 & 확인

```bash
docker compose up -d --wait                               # 저장소 루트
cd 09-backend-integration/node/support-assistant
npm install && npm run dev                                # http://localhost:8091

curl -s localhost:8091/tickets | python3 -m json.tool --no-ensure-ascii
curl -s localhost:8091/tickets/999                         # 404
curl -s -X POST localhost:8091/tickets -H 'Content-Type: application/json' -d '{"customerName":" ","title":"t"}'   # 400
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT id, customer_name, status FROM support_node.ticket"
```

## 실제로 돌려본 결과 (2026-12-03, Node 20.20.1)

| 확인 | 결과 |
| --- | --- |
| 시작 | ✅ `support_node` 스키마·테이블 생성, 로그 `샘플 문의 3건 등록` |
| `GET /tickets` | ✅ 3건 (김민수 환불 문의 / 이지은 로그인 오류 / 박준호 단체 주문), `id` 가 숫자 |
| `GET /tickets/999` | ✅ 404 `{"type":"about:blank","title":"Not Found","status":404,"detail":"문의를 찾을 수 없습니다. id=999",...}` |
| `GET /tickets/abc` | ✅ 400 `id 는 양의 정수여야 합니다: abc` |
| `POST /tickets` 공백·누락 | ✅ 400 + `errors: [{field:"customerName", message:"공백일 수 없습니다"}, {field:"content", message:"필수 값입니다"}]` |
| `POST /tickets` 깨진 JSON | ✅ 400 `요청 본문이 올바른 JSON 이 아닙니다.` |
| `POST /tickets` → `POST /tickets/4/answer` | ✅ 201 `status: OPEN` → 200 `status: ANSWERED` |

## 실습 과제

- [ ] `GET /tickets?status=OPEN` 필터 추가 (zod 로 쿼리 문자열 검증 → `TICKET_STATUSES` 재사용)
- [ ] `withTransaction` 안에서 일부러 에러를 던져 ROLLBACK 되는지 확인
- [ ] `setTypeParser` 줄을 지우고 `GET /tickets` → `id` 가 `"1"` (문자열) 로 바뀌는 것 확인

## 다음

→ [Step 01. LLM 으로 답변 초안 만들기](step01-llm-draft.md)
