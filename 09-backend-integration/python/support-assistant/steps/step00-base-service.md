# Step 00 (Python). 기존 서비스 — 문의 CRUD (AI 없음)

> 목표: AI 를 붙일 "평범한 백엔드 서비스" 를 FastAPI 로 준비한다. 기능·API·응답 JSON 은 [Spring step00](../../../spring/support-assistant/steps/step00-base-service.md) 과 같다.
> 여기서는 **Spring 과 달라지는 점**(DI, 검증, 트랜잭션, 스레드)만 설명한다.

> 📌 노트 인용 — [멀티 스키마 구성](../../../../docs/notes/rag-support-assistant.md#멀티-스키마-구성)
>
> 앱과 DB 연결 하나로 `support.ticket`, `rag.chunks` 를 각각 조회 가능
>
> → 이 step 은 문의 테이블만. Python 판은 Spring 과 같은 DB 를 쓰되 스키마를 **`support_py`** 로 나눴다 (세 언어가 같은 DB 에서 서로 안 섞이게).

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] --> R["ticket/router.py<br/>APIRouter /tickets"]
    R -- "Depends" --> S["TicketService"]
    S -- "with db.connection()" --> REPO["ticket/repository.py<br/>(SQL)"]
    REPO --> T[("support_py.ticket")]
    A["assistant/ (step01~)"] -. "나중에 호출만" .-> S

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class R,S,REPO,T done
    class A todo
```

### 구조

```mermaid
classDiagram
    direction LR
    class router {
        <<APIRouter /tickets>>
        GET ""
        GET /ticket_id
        POST "" → 201
        POST /ticket_id/answer
    }
    class TicketService {
        -Database db
        +find_all() list~TicketResponse~
        +get(id) TicketResponse
        +create(CreateTicketRequest) TicketResponse
        +answer(id, AnswerRequest) TicketResponse
    }
    class repository {
        <<module, SQL>>
        init_schema(conn)
        find_all(conn)
        find_by_id(conn, id)
        insert(conn, ...)
        update_answer(conn, id, answer)
    }
    class Database {
        +connection() contextmanager
    }
    class TicketResponse {
        <<Pydantic>>
        id, customerName, title, content, status, answer, createdAt
    }
    router --> TicketService : Depends
    TicketService --> Database
    TicketService --> repository
    TicketService ..> TicketResponse
```

## 흐름

```
POST /tickets  {"customerName":"홍길동", ...}
 → Pydantic 이 본문 검증 (실패: 422, 핸들러까지 안 옴)
 → router.create(req, service=Depends(get_ticket_service))     ← 스레드 풀의 워커 스레드에서 실행
 → TicketService.create: with db.connection() as conn, conn.transaction(): INSERT ... RETURNING *
 → TicketResponse (JSON, camelCase) + 201
```

## 추가한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/main.py` | 앱 조립, lifespan(테이블 생성·샘플 3건) | `SupportAssistantApplication`, `TicketDataInitializer` |
| `app/dependencies.py` | `get_database`, `get_ticket_service` (`@lru_cache` 싱글톤) | `@Configuration`, 생성자 주입 |
| `app/common/config.py` | 환경변수 → `Settings` | `application.yml`, `AiProperties` |
| `app/common/db.py` | `Database.connection()` (요청마다 연결, autocommit) | `DataSource` |
| `app/common/errors.py` | `NotFoundError` → 404 `problem+json` | `GlobalExceptionHandler`, `ProblemDetail` |
| `app/ticket/models.py` | 요청/응답 Pydantic 모델, `TicketStatus`, `NotBlank` | `TicketDto`, `TicketStatus` |
| `app/ticket/repository.py` | DDL + SQL | `Ticket`(엔티티), `TicketRepository` |
| `app/ticket/service.py` | 조회/등록/답변 | `TicketService` |
| `app/ticket/router.py` | REST API | `TicketController` |

## 핵심 포인트

### 1. `Depends` = 생성자 주입

```python
@router.get("/{ticket_id}")
def get(ticket_id: int, service: TicketService = Depends(get_ticket_service)) -> TicketResponse:
```

- `get_ticket_service()` 는 `@lru_cache` 라 한 번만 만든다 → 싱글톤 Bean.
- 테스트에서 `app.dependency_overrides[get_ticket_service] = lambda: FakeTickets()` → `@MockBean` 자리 (`tests/test_assistant_api.py`).

### 2. 검증 실패는 422 (Spring 은 400)

> **step10 에서 바뀜 (2026-12-04)**: 상담원 화면 하나가 세 백엔드를 쓰자 이 차이가 실제로 문제가 됐다 (화면에 "[object Object]"). `app/common/errors.py` 의 `RequestValidationError` 핸들러로 **400 Problem Details + `errors: [{field, message}]`** 로 맞췄다 (Node·Spring 과 같은 모양, `"Value error, "` 접두어도 뗌). 아래는 바꾸기 전 FastAPI 기본 동작 설명이다.

```python
NotBlank = Annotated[str, AfterValidator(_not_blank)]   # @NotBlank
```

- Pydantic `min_length=1` 은 `"   "` 를 통과시킨다 → `@NotBlank` 와 같게 하려고 검증 함수를 붙였다.
- FastAPI 는 검증 실패를 **422** + `{"detail":[...]}` 로 돌려준다. Spring `@Valid` 는 400. 프론트가 두 백엔드를 다 쓴다면 이 차이를 알아야 한다 (FastAPI 에서 `RequestValidationError` 핸들러를 덮어쓰면 400 으로 맞출 수도 있다).
- 경로 변수 타입도 같다: `/tickets/abc` → FastAPI 422, Spring 400.

### 3. 트랜잭션 = `with conn.transaction():`

```python
with self._db.connection() as conn, conn.transaction():   # BEGIN ... COMMIT (예외면 ROLLBACK)
    return TicketResponse.from_row(repository.insert(conn, ...))
```

- 연결은 `autocommit=True` 로 연다 → 조회는 문장 하나로 끝 (readOnly 트랜잭션 자리), 쓰기만 `transaction()` 으로 묶는다.
- JPA 가 없어서 **더티 체킹이 없다**. `ticket.answer(...)` 대신 `UPDATE ... RETURNING *` 을 직접 쓴다.
- 연결 풀이 없어서(이 env 에 `psycopg_pool` 없음) 요청마다 연결을 연다. 운영이라면 `ConnectionPool` (= HikariCP) 로 바꾸고 `Database.connection()` 안만 고친다.

### 4. `def` 와 `async def` — 이 step 은 `def`

- psycopg 동기 드라이버를 쓰므로 핸들러를 일반 `def` 로 썼다. FastAPI 는 `def` 핸들러를 **스레드 풀**(AnyIO, 기본 40개)에서 돌린다 = Tomcat 워커 스레드와 같은 그림.
- `async def` 안에서 동기 DB 호출을 하면 이벤트 루프 하나가 통째로 멈춘다 (모든 요청이 대기). `async def` 로 가려면 드라이버도 비동기(`psycopg.AsyncConnection`)로.

### 5. 스키마·테이블은 앱이 시작할 때

`lifespan` 에서 `CREATE SCHEMA/TABLE IF NOT EXISTS` + 비어 있으면 샘플 3건. Spring 은 `infra/init.sql`(스키마) + `ddl-auto: update`(테이블). 실무라면 둘 다 마이그레이션 도구 (Flyway / Alembic).

## 실행 & 확인

```bash
docker compose up -d --wait                                  # 저장소 루트
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092

curl localhost:8092/tickets
curl -X POST localhost:8092/tickets -H 'Content-Type: application/json' \
  -d '{"customerName":"홍길동","title":"배송 문의","content":"언제 도착하나요?"}'
curl localhost:8092/tickets/999                              # 404 problem+json
curl -X POST localhost:8092/tickets -H 'Content-Type: application/json' \
  -d '{"customerName":" ","title":"t","content":"c"}'        # 422
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "select id, title, status from support_py.ticket;"
```

## 실제로 돌려본 결과 (2026-12-03)

| 확인 | 결과 |
| --- | --- |
| 앱 시작 | ✅ `support_py.ticket`, `support_py.ticket_classification` 생성, 샘플 3건 (김민수 환불 / 이지은 로그인 / 박준호 단체 주문) |
| `GET /tickets` | ✅ 3건, Spring 과 같은 camelCase JSON |
| `GET /tickets/999` | ✅ 404 `{"type":"about:blank","title":"Not Found","status":404,"detail":"문의를 찾을 수 없습니다. id=999"}` |
| 공백 이름으로 등록 | ✅ 422 `"Value error, 공백일 수 없습니다"` |
| 찾은 문제 | `created_at` 을 DB `now()` 로 넣었더니 **UTC**(컨테이너 시간대)로 저장돼 9시간 어긋남 → 앱이 `datetime.now()` 를 넘기도록 수정 (Spring `LocalDateTime.now()` 와 같게) |

## 실습 과제

- [ ] `GET /tickets?status=OPEN` 상태 필터 (FastAPI 는 쿼리 파라미터를 함수 인자로: `status: TicketStatus | None = None`)
- [ ] 검증 실패를 Spring 처럼 400 으로 바꾸기 (`@app.exception_handler(RequestValidationError)`)
- [ ] `psycopg_pool` 이 있다면 `Database` 를 `ConnectionPool` 로 바꾸고, 다른 파일이 하나도 안 바뀌는지 확인

## 다음

→ [Step 01. LLM 답변 초안 + LLM 교체 구조](step01-llm-draft.md)
