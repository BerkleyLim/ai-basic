# Step 00. 기존 서비스 — 문의 CRUD (AI 없음)

> 목표: AI 를 붙일 "평범한 백엔드 서비스" 를 준비한다.
> 실무에서 AI 는 빈 프로젝트가 아니라 **이미 돌아가는 서비스**에 붙는다. 그 상황을 재현.

> 📌 노트 인용 — [멀티 스키마 구성](../../../../docs/notes/rag-support-assistant.md#멀티-스키마-구성)
>
> 앱과 DB 연결 하나로 `support.ticket`, `rag.chunks` 를 각각 조회 가능
>
> → 이 step 에서는 `support.ticket` 쪽만 만든다. `rag.chunks` 는 step06.

## 무엇을 만들었나

고객 문의(`support.ticket`) 를 등록/조회하고, 상담원이 답변을 등록하는 API.

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| GET | `/tickets` | 문의 목록 |
| GET | `/tickets/{id}` | 문의 상세 |
| POST | `/tickets` | 문의 등록 |
| POST | `/tickets/{id}/answer` | 상담원 최종 답변 등록 |

시작 시 샘플 문의 3건이 자동 등록된다 (`TicketDataInitializer`).

## 설계도

### 테이블 (`support.ticket`)

```mermaid
erDiagram
    TICKET {
        bigint id PK "IDENTITY"
        varchar customer_name "NOT NULL"
        varchar title "NOT NULL"
        text content "NOT NULL, 고객이 쓴 문의"
        varchar status "OPEN / ANSWERED / CLOSED"
        text answer "상담원 최종 답변 (AI 초안 아님)"
        timestamp created_at "NOT NULL"
    }
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class TicketController {
        GET /tickets
        GET /tickets/id
        POST /tickets
        POST /tickets/id/answer
    }
    class TicketService {
        <<Transactional readOnly>>
        +findAll() List~Response~
        +get(id) Response
        +create(CreateRequest) Response
        +answer(id, AnswerRequest) Response
    }
    class TicketRepository {
        <<JpaRepository>>
    }
    class Ticket {
        <<Entity support.ticket>>
        -Long id
        -String customerName
        -String title
        -String content
        -TicketStatus status
        -String answer
        +answer(String)
    }
    class TicketStatus {
        <<enum>>
        OPEN
        ANSWERED
        CLOSED
    }
    TicketController --> TicketService
    TicketService --> TicketRepository
    TicketRepository --> Ticket
    Ticket --> TicketStatus
```

- Controller 는 `TicketDto` (record) 만 주고받고, 엔티티는 Service 밖으로 나가지 않는다.
- step01 의 `AssistantService` 도 이 `TicketService.get()` 을 **호출만** 한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `ticket/Ticket.java` | 엔티티. `support` 스키마의 `ticket` 테이블 |
| `ticket/TicketDto.java` | 요청/응답 record |
| `ticket/TicketService.java` | 조회/등록/답변 (짧은 트랜잭션) |
| `ticket/TicketController.java` | REST API |
| `common/GlobalExceptionHandler.java` | 404 등 에러 응답 (`ProblemDetail`) |
| `src/main/resources/application.yml` | DB 연결, `.env` import |

## 포인트

### 1. 스키마 분리 (`support` vs `rag`)

```java
@Table(name = "ticket", schema = "support")
```

- 앱 데이터는 `support`, 나중에 붙일 문서/벡터는 `rag` 스키마.
- **DB 는 하나, 연결 풀도 하나**인데 용도별로 나뉘어 있어서 관리가 쉽다.
- 노트의 "멀티 스키마 구성" 그대로 ([설계 노트](../../../../docs/notes/rag-support-assistant.md#멀티-스키마-구성)).
- 스키마는 `infra/init.sql` 에서 컨테이너 최초 실행 시 생성.

### 2. `open-in-view: false`

```yaml
spring.jpa.open-in-view: false
```

- 기본값(true)이면 HTTP 요청이 끝날 때까지 DB 커넥션을 잡고 있다.
- step01 부터 요청 안에서 **수십 초 걸리는 LLM 호출**을 하게 되는데, 그동안 커넥션을 붙잡으면 풀이 금방 고갈된다.
- 그래서 처음부터 꺼둔다.

### 3. `.env` 를 Spring 에서 읽기

```yaml
spring.config.import: optional:file:../.env[.properties]
```

- Python 예제와 **같은 `.env` 파일**(저장소 루트)을 공유한다.
- `optional:` 이라 파일이 없어도 앱은 뜬다.

## 실행 & 확인

```bash
docker compose up -d --wait            # 저장소 루트에서
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun

curl localhost:8090/tickets
curl -X POST localhost:8090/tickets -H 'Content-Type: application/json' \
  -d '{"customerName":"홍길동","title":"배송 문의","content":"언제 도착하나요?"}'
curl localhost:8090/tickets/999        # 404 ProblemDetail 확인
```

DB 직접 확인:

```bash
docker exec -it ai-basic-postgres psql -U ai -d ai_basic -c "select id, title, status from support.ticket;"
```

## 실습 과제

- [ ] 문의에 `category` 필드 추가 (step03 에서 AI 가 자동으로 채울 자리)
- [ ] `GET /tickets?status=OPEN` 상태 필터 추가

## 다음

→ [Step 01. LLM 으로 답변 초안 만들기](step01-llm-draft.md)
