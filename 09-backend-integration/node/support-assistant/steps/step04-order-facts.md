# Step 04 (Node). 주문 조회를 붙인 정확한 초안 (워크플로 + 업무 규칙은 코드로)

> 목표: "상품을 못 받았어요" 문의에 **고객의 실제 주문 상태**를 근거로 초안을 쓴다. 경과일 계산과 규정 적용(무료 취소·환불 가능)은 **코드가** 하고, LLM 은 글쓰기만 한다.
> 선행: [step03](step03-classification.md), Python [05 Agent](../../../../05-agent/README.md) (워크플로 vs 에이전트 실측), [08 DESIGN.md](../../../../08-integration/DESIGN.md)
> 같은 내용 Spring 판: [step04](../../../spring/support-assistant/steps/step04-order-facts.md) (왜 Tool Calling 대신 워크플로인지, 업무 규칙은 코드, 오늘 날짜 주입) — **설명은 그쪽, 여기는 Node 에서 달라지는 점 위주**
> 실습: [연습장(`node/practice`) step04](../../practice/README.md) (`orderFacts` 업무 규칙, 테스트 5개)

> 📌 노트 인용 — [이 저장소에서의 학습 순서와 연결](../../../../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)
>
> "문의 조회 / 문서 검색"을 툴로 → 에이전트
>
> → 원래 계획은 "LLM 이 주문 조회 툴을 고르는" Tool Calling 이었다. 그런데 05 에서 7B 자체 LLM 에이전트는 툴 호출을 글자로 쓰고, 주문번호를 지어내고, 날짜를 확인하지 않고 "7일 이내" 라고 우겼다. 그래서 **순서는 코드가 정하는 워크플로**로 바꿨다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    API["POST .../draft (/stream)"] --> S["AssistantService.context()"]
    S --> T["TicketService.get<br/>(문의)"]
    S -- "주문 관련 문의일 때만<br/>(ORDER_WORDS)" --> O["OrderService.findByCustomer<br/>(기존 주문 시스템, 조회 전용)"]
    O --> F["orderFacts(orders, today())<br/>경과일 · 무료 취소 · 환불 가능<br/>= 업무 규칙 (코드)"]
    F --> P["프롬프트 &lt;orders&gt; 사실 + &lt;ticket&gt;"]
    P --> L{{"LlmClient<br/>(글쓰기만)"}}

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,O,F,P,L done
```

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class AssistantService {
        +draft(ticketId)
        +streamDraft(ticketId, onToken, signal)
        +context(ticketId) DraftContext
        -today : Today
    }
    class DraftContext {
        <<interface>>
        Ticket ticket
        string[] orderFacts
    }
    class clock_ts {
        type Today = () => LocalDate
        systemToday (로컬 시간대)
    }
    class OrderService {
        +findByCustomer(name) Order[]
        +findById(orderId) Order | null
    }
    class orderFacts_ts {
        +orderFacts(orders, today) string[]
        +fact(order, today) string
        +daysBetween(from, to) number
    }
    class customer_order {
        <<table support_node>>
        bigint id (주문번호)
        varchar status
        date ordered_at
        date delivered_at
    }
    AssistantService --> OrderService
    AssistantService --> orderFacts_ts
    AssistantService --> clock_ts
    AssistantService ..> DraftContext
    OrderService --> customer_order
```

의존 방향: `assistant → order`, `assistant → ticket`. **`order` 는 `assistant` 를 모른다** (기존 주문 시스템 자리).

## 흐름

```
문의 1 (김민수): "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?"
  → 주문 관련 문의 (주문, 상품, 환불, 못 받) → 김민수 주문 조회 (ordered_at DESC)
  → orderFacts (today() = '2026-12-03'):
      주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**
      주문 1002 (충전 케이블 2개, 배송 완료): 수령 60일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요
  → userMessage = "<orders>\n...\n</orders>\n<ticket>..." → LLM 은 이 사실로 초안만 쓴다
  ← 200 {..., "orderFacts": [위 두 줄]}

문의 2 (이지은): "비밀번호를 변경한 뒤로 로그인이 안 됩니다"
  → 주문 관련 아님 → 주문 조회 안 함, orderFacts: []
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `src/order/order.ts` | `ORDER_STATUSES` (`as const`), `Order` 타입, `LocalDate = string` | `CustomerOrder`, `OrderStatus`, `OrderDto` |
| `src/order/orderRepository.ts` | `support_node.customer_order` DDL, 고객별·번호별 조회 (SQL 직접) | `CustomerOrderRepository` |
| `src/order/orderService.ts` | 조회 전용 서비스 (`findById` 는 step05 MCP 용) | `OrderService` |
| `src/order/orderSeed.ts` | 샘플 주문 3건 (1002 배송완료일 2026-10-04 포함) | `OrderDataInitializer` |
| `src/db/pool.ts` | **DATE 타입 파서** — `'YYYY-MM-DD'` 문자열 그대로 | (JPA 가 `LocalDate` 로 해 줌) |
| `src/assistant/clock.ts` | `type Today = () => LocalDate`, `systemToday` | `ClockConfig` (`Clock` Bean) |
| `src/assistant/order/orderFacts.ts` | 주문 → 사실 문장, `daysBetween` (순수 함수) | `OrderFacts.java` |
| `src/assistant/assistantService.ts` | `ORDER_WORDS`, `context()`, `<orders>` 프롬프트, system 규칙 2줄, 생성자에 `orderService`·`today` | `AssistantService` |
| `src/assistant/assistantRouter.ts` | 스트리밍 `done` 이벤트에 `orderFacts` 추가 | (Spring 판 done 에는 없음) |
| `src/app.ts`, `src/server.ts` | 조립 (`createApp(pool, llm, today?)`), 테이블 + 샘플 | 컴포넌트 스캔 |
| `test/orderFacts.test.ts` | 업무 규칙 4개 (Spring 과 같음) + 날짜 계산 1개 | `OrderFactsTest` |
| `test/assistantContext.test.ts` | 주문 문의만 주문 조회 · `<orders>` 위치 (가짜 서비스) | (없음, Node 에서 추가) |

## 핵심 포인트 (Node 에서 달라지는 것)

공통 설명(워크플로 vs Tool Calling 실측, 업무 규칙은 코드, 조회 전용)은 [Spring step04 핵심 포인트](../../../spring/support-assistant/steps/step04-order-facts.md#핵심-포인트)를 본다.

### 1. 날짜는 `Date` 가 아니라 문자열 — **pg 기본값이면 하루가 밀린다 (실측)**

Java 에는 시간대 없는 날짜 `LocalDate` 가 있지만, JS 의 `Date` 는 항상 "시각" 이다. `pg` 는 기본으로 DATE 컬럼을 **서버 시간대 자정의 `Date`** 로 바꾸고, `res.json()` 은 그걸 UTC 로 찍는다.

```
배송완료일 DATE '2026-10-04'  (PC 시간대 Asia/Seoul)
pg 기본 파서 → JSON: "2026-10-03T15:00:00.000Z"   ← 하루 전 날짜처럼 보인다 (이번에 직접 찍어 확인)
```

그래서 `db/pool.ts` 에 한 줄:

```ts
pg.types.setTypeParser(pg.types.builtins.DATE, (value) => value); // '2026-10-04' 그대로 (= LocalDate)
```

경과일은 두 문자열을 **UTC 자정**으로 읽어 뺀다 (`daysBetween`). 로컬 자정끼리 빼면 서머타임이 있는 시간대에서 23시간짜리 하루가 생긴다 — 그래서 `Math.round` 와 UTC 를 같이 쓴다 (= `ChronoUnit.DAYS.between`).

### 2. 오늘 날짜 주입: `Clock` Bean 대신 함수 하나

```ts
export type Today = () => LocalDate;                       // = Clock
constructor(..., private readonly today: Today = systemToday) {}
new AssistantService(ticketService, orderService, llm, () => '2026-12-03'); // 테스트
```

함정: `new Date().toISOString().slice(0, 10)` 은 **UTC 날짜**다. 한국 시간 00:00~09:00 에는 어제가 나온다. `systemToday` 는 `getFullYear/getMonth/getDate`(로컬 시간대)로 만든다 (= `Clock.systemDefaultZone()`).

### 3. `switch` 완전성 검사 + `null` 은 컴파일러가 막는다

- 상태별 한국어는 `Record<OrderStatus, string>` → 상태를 추가하면 여기서 **컴파일 오류** (Java `switch` 식의 완전성 검사와 같은 효과).
- `deliveredAt: string | null` 이라 `null` 확인 없이 `daysBetween(o.deliveredAt, ...)` 를 쓰면 컴파일이 안 된다. Spring 판은 배송완료인데 날짜가 비어 있으면 실행 중 NPE → Node 판은 "배송완료일 정보 없음 → 담당자 확인 필요" 문장으로 처리.

### 4. 가짜 객체로 워크플로 테스트 (Spring 에는 없는 테스트)

생성자로 받으니 `{ findByCustomer: async () => [...] } as unknown as OrderService` 로 바로 갈아 끼운다 (Mockito 없이). `test/assistantContext.test.ts` 에서 "로그인 문의는 주문을 **조회조차 하지 않는다**" 와 "`<orders>` 가 `<ticket>` 앞에 온다" 를 확인한다.

### 5. 스트리밍 `done` 에도 `orderFacts` (의도한 차이)

Spring 판은 스트리밍의 `done` 이벤트에 model·토큰 수만 보낸다. 스트리밍 화면에서도 초안의 근거를 보여 줄 수 있게 Node 는 `orderFacts` 를 같이 보낸다.

## 실행 & 확인

```bash
cd 09-backend-integration/node/support-assistant && npm run dev
curl -s -X POST localhost:8091/assistant/tickets/1/draft | python3 -m json.tool --no-ensure-ascii   # orderFacts 확인
curl -s -X POST localhost:8091/assistant/tickets/2/draft | python3 -m json.tool --no-ensure-ascii   # 로그인 문의: orderFacts []
npx vitest run test/orderFacts.test.ts test/assistantContext.test.ts
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT id, customer_name, status, ordered_at, delivered_at FROM support_node.customer_order"
```

## 실제로 돌려본 결과 (2026-12-03, qwen2.5:7b, PC 부하 매우 높음 load average 300~400 — 생성 타임아웃을 이번 실행만 `LOCAL_LLM_TIMEOUT_MS=600000`)

| 확인 | 결과 |
| --- | --- |
| `npx tsc --noEmit` | ✅ 오류 없음 |
| `npx vitest run` (완성본 전체) | ✅ 6개 파일, 26개 통과 (이번 step 추가: orderFacts 5 + assistantContext 2 + step05 MCP 4) |
| 기동 로그 | `샘플 주문 3건 등록` → `support_node.customer_order` 생성 |
| pg 기본 DATE 파서로 1002 배송완료일 조회 | `"2026-10-03T15:00:00.000Z"` (하루 전처럼 보임) → 타입 파서 추가 후 `"2026-10-04"` |

**문의 1 초안 (`POST /assistant/tickets/1/draft`, 220.3s, 토큰 in/out 362 / 232 — 입력 토큰 수가 Spring 판 362 와 같다 = 같은 프롬프트)**

```json
"orderFacts": [
  "주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**",
  "주문 1002 (충전 케이블 2개, 배송 완료): 수령 60일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요"
]
```

초안 (발췌): "주문 1001 … 결제 후 12일째 주문상품이 미출고되어 7일이 지나 주문 취소가 가능하므로 …" / "주문 1002 에 대해서는 이미 수령하신 제품이므로, 현재 환불이 불가능합니다. **그러나 하자 발생 시 환불이 가능하므로** … [확인 필요: 하자 환불의 특별 예외 사항 …]"

- ✅ 1001 은 코드가 계산한 사실(12일째, 7일 지나 취소 가능)을 **그대로** 썼다. 날짜를 다시 계산하지 않았다
- ⚠️ 1001 에서 "**배송비 없이**" 가 빠졌다 (취소 가능만 말함)
- ⚠️ 1002 는 "하자 환불 기간(30일)도 지남" 인데 "하자 발생 시 환불이 가능" 이라고 **반대로** 읽었다. 사실 문장의 "하자" 라는 단어에 끌려간 것으로 보인다. 다만 바로 뒤 `[확인 필요]` 와 "담당자에게 문의" 로 넘겼다. Spring 판 실행(같은 날)에서는 제대로 썼다 → 같은 입력이어도 결과가 흔들린다
  - 대책 후보: 사실 문장을 "환불 불가(하자 포함), 예외는 담당자" 처럼 **결론을 앞에** 두기 / 출력 가드레일(step08)에서 `orderFacts` 와 모순되는 문장 검사 / 평가셋(step08)에 이 사례 넣기

### 스트리밍 확인 (문의 2)

`POST /assistant/tickets/2/draft/stream` → 토큰 이벤트 303개, 서버 로그 `ttftMs=52725 elapsedMs=135840`, `in=249 out=314` (입력 토큰이 Spring 판 문의 2 의 249 와 같다 = `<orders>` 가 안 붙었다).

- ✅ `done` 이벤트: `{"model":"qwen2.5:7b","inputTokens":249,"outputTokens":314,"orderFacts":[]}` — 로그인 문의라 주문 조회 안 함
- ✅ 브라우저 규칙(`data:` 뒤 공백 **정확히 1개만** 제거, 같은 이벤트의 `data:` 여러 줄은 `\n` 으로 잇기)으로 다시 이어 붙이니 띄어쓰기·줄바꿈이 자연스럽다: "안녕하세요. [회사이름] 고객센터입니다.\n\n제목: 로그인 관련 문의에 대한 답변 …" (`data:  [` 처럼 공백 두 개 = 구분 공백 + 토큰 앞 공백이 그대로 살아남음)
- ⚠️ 내용 문제는 Spring 판과 같다: `[회사이름]`·`[상담원 이름]` 자리표시자, "비밀번호 찾기" 안내 없음 → 규정 문서 검색(step07) 전이라서. 이번에는 지어낸 연락처는 없었다

## 실습 과제

- [ ] 연습장(`node/practice`) step04: `orderFacts` (`npx vitest run test/step04` 초록 5개)
- [ ] 규정 변경 연습: "무료 취소 7일 → 5일" 로 바꾸면 고칠 곳은? (상수 + 테스트, 프롬프트는 그대로)
- [ ] 1002 사실 문장을 "결론 먼저" (`환불 불가 (하자 환불 30일도 지남) → 예외는 담당자 확인`) 로 바꾸고 같은 문의를 3번 돌려 오독이 줄어드는지 비교
- [ ] `db/pool.ts` 의 DATE 파서 줄을 지우고 `GET` 으로 주문을 받아 보기 (하루 밀리는 것 눈으로 확인), `TZ=UTC npm run dev` 로도

## 다음

→ [Step 05. 이 앱의 문의·주문 조회를 MCP 서버로 노출](step05-mcp-server.md)
