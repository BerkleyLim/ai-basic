# Step 04. 주문 조회를 붙인 정확한 초안 (워크플로 + 업무 규칙은 코드로)

> 목표: "상품을 못 받았어요" 문의에 **고객의 실제 주문 상태**를 근거로 초안을 쓴다. 경과일 계산과 규정 적용(무료 취소·환불 가능)은 **코드가** 하고, LLM 은 글쓰기만 한다.
> 선행: [step03](step03-classification.md), Python [05 Agent](../../../../05-agent/README.md) (워크플로 vs 에이전트 실측), [08 DESIGN.md](../../../../08-integration/DESIGN.md#옮길-때-꼭-지킬-것-지금까지-실제로-난-사고)
> 실습: [연습장 step04](../../practice/README.md) (`OrderFacts` 업무 규칙, 테스트 5개)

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
    S -- "주문 관련 문의일 때만" --> O["OrderService.findByCustomer<br/>(기존 주문 시스템, 조회 전용)"]
    O --> F["OrderFacts.of(orders, today)<br/>경과일 · 무료 취소 · 환불 가능<br/>= 업무 규칙 (코드)"]
    F --> P["프롬프트 &lt;orders&gt; 사실 + &lt;ticket&gt;"]
    P --> L{{"LlmClient<br/>(글쓰기만)"}}

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,O,F,P,L done
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class AssistantService {
        +draft(ticketId)
        +streamDraft(ticketId, onToken)
        ~context(ticketId) Context
        ORDER_WORDS
    }
    class Context {
        <<record>>
        TicketDto.Response ticket
        List~String~ orderFacts
    }
    class OrderService {
        +findByCustomer(name) List~OrderDto~
    }
    class OrderFacts {
        +of(orders, today) List~String~
        ~fact(order, today) String
    }
    class CustomerOrder {
        <<Entity support.customer_order>>
        Long id (주문번호)
        OrderStatus status
        LocalDate orderedAt
        LocalDate deliveredAt
    }
    AssistantService --> OrderService
    AssistantService --> OrderFacts
    AssistantService ..> Context
    OrderService --> CustomerOrder
```

## 흐름

```
문의 1 (김민수): "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?"
  → 주문 관련 문의 (상품, 환불, 못 받) → 김민수 주문 조회
  → OrderFacts (오늘 기준 계산):
      주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 배송비 없이 주문 취소 가능
      주문 1002 (충전 케이블 2개, 배송 완료): 수령 60일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요
  → LLM 은 이 사실로 초안만 쓴다

문의 2 (이지은): "비밀번호를 변경한 뒤로 로그인이 안 됩니다"
  → 주문 관련 아님 → 주문 정보 안 넣음 (08 통합: 로그인 문의에 배송 안내가 섞였던 문제)
```

## 추가 / 변경한 파일

| 파일 | 역할 |
| --- | --- |
| `order/CustomerOrder`, `OrderStatus`, `CustomerOrderRepository`, `OrderService`, `OrderDto` | **기존 주문 시스템 흉내** (조회 전용, `support.customer_order`). AI 쪽은 읽기만 |
| `order/OrderDataInitializer` | 샘플 주문 3건 (02 MCP 서버 데이터와 같음, 배송완료일 추가) |
| `assistant/order/OrderFacts.java` | 주문 → 사실 문장. **경과일·규정 적용은 코드** (순수 함수, 오늘 날짜를 인자로) |
| `assistant/ClockConfig.java` | `Clock` Bean — 테스트에서 날짜 고정 |
| `assistant/AssistantService.java` | `context()` 워크플로 (주문 관련 문의만 주문 조회), `<orders>` 프롬프트, system 규칙 추가 |
| `assistant/AssistantDto.java` | `DraftResponse.orderFacts` — 상담원이 초안의 근거를 확인 |
| `test/.../OrderFactsTest.java` | 업무 규칙 테스트 4개 (05 의 "61일인데 7일 이내" 사례 포함) |

## 핵심 포인트

### 1. Tool Calling 대신 워크플로 — 근거는 실측

| | 에이전트 (Tool Calling) | 워크플로 (이번 step) |
| --- | --- | --- |
| 주문 조회 여부·순서 | LLM 이 정함 | 코드가 정함 (주문 관련 문의면 항상) |
| 05 실측 (7B) | 툴 호출 형식 오류, 주문번호 12345 지어냄, 작업 미완료 | 해당 없음 |
| LLM 호출 | 2~5번 | **1번** |

### 2. 업무 규칙은 코드, LLM 은 글쓰기

```java
// LLM 에게 "주문일은 11/21 이야, 오늘은 12/3 이야" 를 주고 계산을 맡기지 않는다
OrderFacts.of(orders, LocalDate.now(clock));   // "결제 후 12일째 미출고 → 배송비 없이 주문 취소 가능"
```

system 에도 "`<orders>` 의 사실은 시스템이 계산한 것이니 날짜를 다시 계산하지 말고 따른다" 를 넣었다. 규정이 바뀌면 **코드(+테스트)** 를 고친다 — 프롬프트를 고치는 것보다 검증하기 쉽다.

### 3. 오늘 날짜도 주입한다 (`Clock`)

`LocalDate.now()` 를 직접 부르면 테스트가 날짜에 따라 깨진다. `Clock` Bean 을 주입하고, 테스트·`OrderFacts` 는 날짜를 인자로 받는다.

### 4. 기존 주문 시스템은 조회 전용

`order/` 패키지는 "기존 주문 시스템" 자리다. AI 기능은 `OrderService` 로 **읽기만** 한다 (DESIGN.md: 문의·주문 조회는 조회 전용, 수정 툴 없음). 실무에서는 기존 주문 API 호출이나 DB 뷰가 이 자리에 온다.

## 실행 & 확인

```bash
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun
curl -s -X POST localhost:8090/assistant/tickets/1/draft | python3 -m json.tool --no-ensure-ascii   # orderFacts 확인
curl -s -X POST localhost:8090/assistant/tickets/2/draft | python3 -m json.tool --no-ensure-ascii   # 로그인 문의: orderFacts 비어 있음
./gradlew test --tests "*OrderFactsTest"
```

## 실제로 돌려본 결과 (2026-12-03, qwen2.5:7b, PC 부하 매우 높음 — 생성 타임아웃을 이번 실행만 600s 로)

| 문의 | orderFacts (코드가 계산) | 토큰 in/out | 시간 |
| --- | --- | --- | --- |
| 1 상품 못 받음 | 주문 1001: 결제 후 12일째 미출고 → **배송비 없이 주문 취소 가능** / 주문 1002: 수령 60일째 → 하자 환불 기간도 지남, 담당자 확인 | 362 / 297 | 409s |
| 2 로그인 오류 | (없음 — 주문 관련 문의 아님) | 249 / 284 | 185s |

- ✅ 문의 1 초안이 **코드가 계산한 사실을 그대로** 썼다: "12일째 지연, 7일이 지나 배송비 없이 취소 가능", "1002 는 60일이 지나 환불 기간도 지남 → 담당자 확인". LLM 이 날짜를 다시 계산하지 않았다 (05 에서 "61일인데 7일 이내" 라고 우겼던 문제가 사라짐)
- ✅ 문의 2 는 주문 정보를 넣지 않았다 (08 의 "로그인 문의에 배송 안내" 문제 없음)
- ⚠️ 남은 문제 (step07·08 에서): `[회사명]`, `[주문취소 페이지 링크]` 자리표시자, 문의 2 에 **지어낸 연락처 "010-XXXX-XXXX"** 와 "비밀번호 찾기" 안내 누락 → 아직 규정 문서 검색(RAG, step07)이 없어서. 출력 가드레일(step08)에서 지어낸 연락처도 잡아야 한다
- 첫 실행(기본 120s)은 부하로 두 건 모두 **시간 초과 503** → 로그가 "연결 실패" 로 찍히던 것을 원인별 메시지로 고침 (`OpenAiCompatibleLlmClient.unavailableMessage`)

## 실습 과제

- [ ] 연습장 step04: `OrderFacts` (`./gradlew test --tests "*step04*"` 초록 5개)
- [ ] 규정 변경 연습: "무료 취소 7일 → 5일" 로 바꾸면 고칠 곳은? (상수 + 테스트, 프롬프트는 그대로)
- [ ] (비교) 같은 기능을 Tool Calling 으로 짜 보고(LLM 이 `get_customer_orders` 를 고르게) 05 처럼 실패 유형 기록

## 다음

→ Step 05. 이 앱의 문의·주문 조회를 MCP 서버로 노출
