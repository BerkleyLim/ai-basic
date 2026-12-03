# Step 03 (Node). 문의 자동 분류 (구조화 출력 → 검증 → 옆 테이블 저장)

> 목표: 문의가 들어오면 **카테고리 · 긴급도 · 근거**를 LLM 이 JSON 으로 정하고, 백엔드가 검증해서 DB 에 저장한다. 상담원 화면의 배지·필터·우선순위의 재료.
> 선행: [step02](step02-sse-streaming.md), Python [`01-llm-api/03_structured.py`](../../../../01-llm-api/03_structured.py), 설계서 [08 DESIGN.md](../../../../08-integration/DESIGN.md)
> 같은 내용 Spring 판: [step03](../../../spring/support-assistant/steps/step03-classification.md) (스키마로 묶고 다시 검증, 관대한 검증기, 옆 테이블)
> 실습: [연습장(`node/practice`) step03](../../practice/README.md) (분류 JSON 검증기, 테스트 5개)

> 📌 노트 인용 — [보충 설명](../../../../docs/notes/rag-support-assistant.md#보충-설명)
>
> 상담원이 수정한 내용은 나중에 **평가셋**으로 쓸 수 있다.
>
> → 분류 결과에 **어떤 모델이** 분류했는지 같이 남겨 두면, 모델을 바꾼 뒤 같은 문의로 비교할 수 있다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    API["POST /assistant/tickets/:id/classify"] --> S["ClassificationService"]
    S -- "① 조회 (커넥션 바로 반납)" --> T["TicketService.get"]
    S -- "② tx 밖" --> L{{"LlmClient.generate<br/>+ jsonSchema"}}
    L -- "response_format=json_schema" --> OL["Ollama / vLLM<br/>(스키마대로만 생성)"]
    S -- "③ 다시 검증" --> P["ClassificationParser"]
    S -- "④ 짧은 쓰기 tx<br/>withTransaction + upsert" --> DB[("support_node.ticket_classification<br/>(옆 테이블, ticket 은 그대로)")]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,L,P,DB done
```

### 모듈 / 테이블

```mermaid
classDiagram
    direction LR
    class ClassificationService {
        +classify(ticketId) Classification
        +get(ticketId) Classification
        SCHEMA : JSON 스키마 (enum = TICKET_CATEGORIES, URGENCIES)
    }
    class ClassificationParser {
        +parse(text) ParsedClassification
        코드블록 제거 · 대소문자/한국어 매핑 · OTHER 대체 · reason 필수
    }
    class ClassificationRepository {
        +findByTicketId(id)
        +upsert(client, ...) INSERT ON CONFLICT DO UPDATE
        initClassificationSchema()
    }
    class ticket_classification {
        <<table support_node>>
        bigint ticket_id UNIQUE
        varchar category
        varchar urgency
        text reason
        varchar model
        timestamptz classified_at
    }
    class classification_ts {
        TICKET_CATEGORIES as const
        URGENCIES as const
    }
    ClassificationService --> ClassificationParser
    ClassificationService --> ClassificationRepository
    ClassificationRepository --> ticket_classification
    ClassificationParser ..> classification_ts
```

## 흐름

```
POST /assistant/tickets/1/classify
  1. ticketService.get(1)                                  없으면 404
  2. llmClient.generate({ ..., jsonSchema: SCHEMA })       → response_format: {type:"json_schema", json_schema:{name:"result", strict:true, schema}}
       finish_reason length                                → 422
  3. parser.parse(text)                                    JSON 아님 / reason 없음 → 422
  4. withTransaction(pool, client => repository.upsert(client, ...))
  5. 200 {"ticketId":1,"category":"REFUND","urgency":"HIGH","reason":"…","model":"qwen2.5:7b","classifiedAt":"…"}

GET /assistant/tickets/1/classification                   저장된 값 (LLM 안 부름), 없으면 404
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `src/ai/llmClient.ts` | `LlmRequest.jsonSchema?` (선택 필드 → 기존 호출 코드 안 바뀜) | `LlmRequest(system, user, jsonSchema)` |
| `src/ai/local/openAiCompatibleLlmClient.ts` | 스키마가 있으면 `response_format` 추가 (없으면 필드 자체를 안 보냄) | `@JsonInclude(NON_NULL)` |
| `src/assistant/classify/classification.ts` | `TICKET_CATEGORIES`, `URGENCIES` (`as const`), `Classification` 타입 | `TicketCategory`, `Urgency` enum, `ClassificationDto` |
| `src/assistant/classify/classificationParser.ts` | LLM JSON → 검증된 결과 (순수 함수) | `ClassificationParser.java` |
| `src/assistant/classify/classificationRepository.ts` | 옆 테이블 DDL, 조회, upsert | `TicketClassification` + Repository |
| `src/assistant/classify/classificationService.ts` | 조회 → LLM(tx 밖) → 검증 → 저장(`withTransaction`) | `ClassificationService` (`TransactionTemplate`) |
| `src/assistant/assistantRouter.ts` | `POST .../classify`, `GET .../classification` | `AssistantController` |
| `test/classificationParser.test.ts` | 검증기 4개 (+ `"123"` 같은 객체 아닌 JSON) | `ClassificationParserTest` |

## 핵심 포인트

### 1. enum 대신 `as const` — 값 목록 한 곳에서 타입과 스키마를 같이

```ts
export const TICKET_CATEGORIES = ['REFUND', 'DELIVERY', 'ACCOUNT', 'ORDER', 'PAYMENT', 'OTHER'] as const;
export type TicketCategory = (typeof TICKET_CATEGORIES)[number];        // 'REFUND' | 'DELIVERY' | ...
const SCHEMA = { ..., category: { type: 'string', enum: [...TICKET_CATEGORIES] } };
```

배열은 실행 중에도 있는 값이라 JSON 스키마의 `enum` 에 그대로 넣고, 타입은 컴파일 때 검사한다. 카테고리를 추가하면 스키마·타입·검증기가 같이 바뀐다 (Spring 은 `names(TicketCategory.values())`).

### 2. 스키마로 묶고, 그래도 다시 검증 — `JSON.parse` 결과는 `unknown`

`JSON.parse` 는 `any` 를 돌려주는데, 그대로 믿으면 TypeScript 가 아무것도 못 지켜 준다. 검증기는 `unknown` 으로 받고 `typeof value === 'string'` 으로 하나씩 확인한다. `JSON.parse('123')`, `'null'`, `'[]'` 도 "JSON 이지만 객체가 아님" → `reason` 없음 → 422 (Node 판 테스트에 추가).

| 들어온 것 | 처리 |
| --- | --- |
| ```` ```json {...} ``` ```` | 코드 블록 벗김 |
| `"refund"`, `"배송 문의"`, `"긴급"` | 값 매핑 |
| 목록에 없는 카테고리 | `OTHER` |
| JSON 아님, `reason` 없음 | `AiResponseError` → **422** |

### 3. 트랜잭션 경계: `withTransaction` = `TransactionTemplate`

```ts
const ticket = await this.ticketService.get(ticketId);                     // pool.query, 바로 반납
const result = await this.llmClient.generate({ ..., jsonSchema: SCHEMA }); // tx 밖 (수십 초)
const parsed = this.parser.parse(result.text);
return withTransaction(this.pool, (client) => this.repository.upsert(client, ticketId, parsed, result.model));
```

`pg` 에서 트랜잭션은 **커넥션 하나를 빌려** `BEGIN`~`COMMIT` 해야 한다 (`pool.query` 는 쿼리마다 다른 커넥션일 수 있어서 `pool.query('BEGIN')` 은 틀린 코드). `withTransaction` 은 빌리기 → BEGIN → 작업 → COMMIT/ROLLBACK → **반납(finally)** 을 한 곳에 모았다. Spring 의 self-invocation 함정은 없지만, "이 안에서 LLM 을 부르지 않는다" 는 규칙은 같다.

### 4. 옆 테이블 + upsert 한 문장

`support_node.ticket` 에는 컬럼을 추가하지 않는다. 테이블 생성도 ticket 모듈이 아니라 `classify/` 에서 한다 → AI 기능을 통째로 빼도 기존 서비스는 그대로. 다시 분류하면 `INSERT ... ON CONFLICT (ticket_id) DO UPDATE` 로 덮어쓴다 (조회 후 저장 두 단계보다 동시 요청에 안전).

## 실행 & 확인

```bash
cd 09-backend-integration/node/support-assistant && npm run dev
curl -s -X POST localhost:8091/assistant/tickets/1/classify | python3 -m json.tool --no-ensure-ascii
curl -s localhost:8091/assistant/tickets/1/classification         # 저장된 결과 (LLM 안 부름)
npx vitest run test/classificationParser.test.ts
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT ticket_id, category, urgency, model FROM support_node.ticket_classification"
```

## 실제로 돌려본 결과

2026-12-03, qwen2.5:7b, **PC 부하 매우 높음** (load average 600~750). 세 건을 차례로.

| 문의 | category | urgency | reason | 시간 (curl) | 토큰 in/out |
| --- | --- | --- | --- | --- | --- |
| 1 환불 (10일째 미수령) | REFUND | HIGH | "고객이 주문한 상품을 받지 못하고 환불을 요청하기 때문에 중요합니다." | 266.8s (LLM 254.1s) | 238 / 47 |
| 2 로그인 오류 | ACCOUNT | **NORMAL** | "비밀번호 변경 이후 로그인 실패라는 내용으로 계정 관련 문의입니다." | 62.4s | 242 / 43 |
| 3 단체 주문 | ORDER | NORMAL | "고객이 단체 주문에 대한 할인 정보 문의를 함." | 39.9s | 237 / 40 |

- ✅ 스키마 덕분에 세 번 모두 바로 해석 가능한 JSON (검증 실패 0), 출력 토큰 40~47개
- ✅ **Spring 판과 분류가 똑같다** (REFUND/HIGH, ACCOUNT/NORMAL, ORDER/NORMAL) — 같은 모델·프롬프트·스키마면 언어가 달라도 같은 결과
- ✅ `GET .../2/classification` 은 저장된 값 (LLM 안 부름), `POST .../999/classify` 404 (LLM 안 부름), `GET .../999/classification` 404 `분류 결과가 없습니다. ticketId=999`
- ✅ `support_node.ticket_classification` 생성, `ticket_id` UNIQUE 제약 (`ticket_classification_ticket_id_key`), `support_node.ticket` 컬럼은 step00 그대로 7개
- ⚠️ 문의 2: "로그인 불가 = HIGH" 기준인데 NORMAL — Spring 판에서도 같았다. 긴급도는 판단이라 흔들린다 → 분류 평가셋 필요 (실습 과제)
- 첫 호출이 254초로 느린 것은 모델을 다시 올린 탓으로 보인다 (직전까지 다른 작업이 gemma3:4b 를 쓰고 있었음). 이어진 두 건은 38~60초.

## 실습 과제

- [ ] 연습장(`node/practice`) step03: 분류 JSON 검증기 (`npx vitest run test/step03` 초록 5개)
- [ ] 문의 10개로 분류 평가셋 만들기 → 카테고리 정확도, 긴급도 일치율 (Spring 결과와 같은 모델이면 같은가?)
- [ ] `jsonSchema` 를 빼고 같은 요청 → 코드 블록·설명 문장이 섞이는지, 검증기가 받아 주는지
- [ ] `withTransaction` 안으로 LLM 호출을 옮기고, 동시에 분류 10건을 보내 `SELECT count(*) FROM pg_stat_activity WHERE state = 'idle in transaction'` 확인 (왜 밖에 두는지 눈으로 보기)

## 다음

→ [Step 04. 주문 조회를 붙인 정확한 초안 (워크플로 + 업무 규칙은 코드로)](step04-order-facts.md)
