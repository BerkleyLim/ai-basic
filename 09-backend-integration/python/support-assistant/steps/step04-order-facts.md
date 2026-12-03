# Step 04 (Python). 주문 조회를 붙인 정확한 초안 (워크플로 + 업무 규칙은 코드로)

> 목표: "상품을 못 받았어요" 문의에 **고객의 실제 주문 상태**를 근거로 초안을 쓴다. 경과일 계산과 규정 적용(무료 취소·환불 가능)은 **코드가** 하고, LLM 은 글쓰기만 한다. 설계·규정·문장·프롬프트는 [Spring step04](../../../spring/support-assistant/steps/step04-order-facts.md) 와 **글자까지 같다**.
> Python 판에서 달라지는 점: `Clock` Bean 대신 `today: Callable[[], date]` 주입, `ChronoUnit.DAYS.between` 대신 `(today - d).days`, `switch` 식 대신 `match`, JPA 메서드 이름 쿼리 대신 SQL.
> 선행: [step03](step03-classification.md), [05 Agent](../../../../05-agent/README.md) (워크플로 vs 에이전트 실측) · 실습: [연습장 step04](../../practice/README.md) (주문 사실 업무 규칙, 테스트 5개)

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
    S -- "연결 짧게" --> T["TicketService.get<br/>(문의)"]
    S -- "주문 관련 문의일 때만<br/>연결 짧게" --> O["OrderService.find_by_customer<br/>(기존 주문 시스템, 조회 전용)"]
    O --> F["order_facts(orders, today)<br/>경과일 · 무료 취소 · 환불 가능<br/>= 업무 규칙 (코드, 순수 함수)"]
    F --> P["프롬프트 &lt;orders&gt; 사실 + &lt;ticket&gt;"]
    P --> L{{"LlmClient<br/>(글쓰기만, DB 연결 없이)"}}

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,O,F,P,L done
```

### 구조 / 테이블

```mermaid
classDiagram
    direction LR
    class AssistantService {
        +draft(ticket_id) DraftResponse
        +stream_draft(ticket_id) Generator
        +context(ticket_id) Context
        today : Callable[[], date]
    }
    class Context {
        <<dataclass frozen>>
        ticket : TicketResponse
        order_facts : list[str]
    }
    class OrderService {
        +find_by_customer(name) list[OrderResponse]
        +find_by_id(order_id) OrderResponse | None
    }
    class facts {
        <<module, 순수 함수>>
        order_facts(orders, today) list[str]
        fact(order, today) str
    }
    class OrderResponse {
        <<Pydantic>>
        orderId, customerName, item, quantity
        status : OrderStatus
        orderedAt, deliveredAt : date
    }
    AssistantService --> OrderService
    AssistantService --> facts
    AssistantService ..> Context
    OrderService ..> OrderResponse
```

```mermaid
erDiagram
    CUSTOMER_ORDER {
        bigint id PK "주문번호 (IDENTITY 아님: 기존 시스템 번호)"
        varchar customer_name
        varchar item
        int quantity
        varchar status "PREPARING / DELAYED / SHIPPING / DELIVERED"
        date ordered_at
        date delivered_at "배송 전이면 NULL"
        varchar carrier_note
    }
```

## 흐름

```
문의 1 (김민수): "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?"
  → 주문 관련 문의 (주문, 상품, 환불, 못 받) → 김민수 주문 조회
  → order_facts (오늘 기준 계산):
      주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**
      주문 1002 (충전 케이블 2개, 배송 완료): 수령 60일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요
  → LLM 은 이 사실로 초안만 쓴다

문의 2 (이지은): "비밀번호를 변경한 뒤로 로그인이 안 됩니다"
  → 주문 관련 아님 → 주문을 조회하지도, <orders> 를 넣지도 않는다
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/order/models.py` | `OrderStatus` (`StrEnum`), `OrderResponse` (camelCase, Spring `OrderDto` 와 같은 JSON) | `OrderStatus`, `OrderDto` |
| `app/order/repository.py` | `support_py.customer_order` DDL + 샘플 3건 (Spring 과 같은 데이터), 조회 SQL 2개 | `CustomerOrder`, `CustomerOrderRepository`, `OrderDataInitializer` |
| `app/order/service.py` | **기존 주문 시스템 흉내** (조회 전용). `find_by_id` 는 step05 용 | `OrderService` |
| `app/assistant/order/facts.py` | 주문 → 사실 문장. **경과일·규정 적용은 코드** (순수 함수, 오늘 날짜를 인자로) | `OrderFacts` |
| `app/assistant/service.py` | `context()` 워크플로 (`ORDER_WORDS`), `<orders>` 프롬프트, system 규칙 2줄, `today` 주입 | `AssistantService` + `ClockConfig` |
| `app/assistant/models.py` | `DraftResponse.orderFacts` — 상담원이 초안의 근거를 확인 | `AssistantDto.DraftResponse` |
| `app/dependencies.py` | `get_order_service` (싱글톤) | `@Service` |
| `app/main.py` | lifespan 에서 `order_repository.init_schema` | `OrderDataInitializer` |
| `tests/test_order_facts.py` | 업무 규칙 테스트 (Spring 4개 + 문장이 Spring 과 같은지 1개) | `OrderFactsTest` |
| `tests/test_assistant_api.py` | 주문 문의면 `<orders>` / 아니면 주문 조회 안 함 (2개 추가) | (Spring 에는 없음) |

## 핵심 포인트

### 1. Tool Calling 대신 워크플로 — 근거는 실측

| | 에이전트 (Tool Calling) | 워크플로 (이번 step) |
| --- | --- | --- |
| 주문 조회 여부·순서 | LLM 이 정함 | 코드가 정함 (`ORDER_WORDS` 가 있으면 항상) |
| 05 실측 (7B) | 툴 호출 형식 오류, 주문번호 12345 지어냄, 작업 미완료 | 해당 없음 |
| LLM 호출 | 2~5번 | **1번** |

### 2. 업무 규칙은 코드, LLM 은 글쓰기

```python
# LLM 에게 "주문일은 11/21 이야, 오늘은 12/3 이야" 를 주고 계산을 맡기지 않는다
order_facts(orders, self._today())   # "결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**"
```

system 에도 "`<orders>` 의 사실은 시스템이 계산한 것이니 날짜를 다시 계산하지 말고 따른다" 를 넣었다. 규정이 바뀌면 **코드(+테스트)** 를 고친다.

### 3. 오늘 날짜 주입 — `Clock` Bean 대신 함수 하나

```python
class AssistantService:
    def __init__(self, tickets, orders, llm, today: Callable[[], date] = date.today): ...

AssistantService(FakeTickets(), FakeOrders(), llm, today=lambda: date(2026, 12, 3))   # 테스트: Clock.fixed 자리
```

Python 은 함수가 값이라 `Clock` 같은 래퍼 클래스가 필요 없다. 운영 코드는 기본값(`date.today`)을 그대로 쓰고, 테스트만 람다를 넘긴다. (`freezegun` 같은 라이브러리로 `date.today` 를 바꿔치기하는 방법도 있지만, 주입이 더 명시적이고 패키지도 안 늘린다.)

### 4. 경과일 계산: `date - date`

```python
(today - o.orderedAt).days     # timedelta.days. Java: ChronoUnit.DAYS.between(orderedAt, today)
```

`datetime` 이 아니라 `date` 끼리 빼야 시각 때문에 하루가 어긋나지 않는다. 컬럼도 `DATE` (psycopg 가 `datetime.date` 로 돌려준다).

### 5. `match` 는 빠진 case 를 잡아 주지 않는다

Java `switch` 식은 enum 값을 하나 빼먹으면 컴파일 에러다. Python `match` 는 아무 case 도 안 맞으면 **그냥 지나가서 `None` 을 돌려준다** → 함수 끝에 `raise ValueError` 를 둬서 조용한 `None` 을 막았다. (mypy/pyright 의 `assert_never` 로 정적 검사도 가능)

### 6. 주문 사실 문장은 세 언어가 같다

`test_문장이_Spring_판과_글자까지_같다` 가 그걸 고정한다. 같은 모델·같은 프롬프트·같은 사실이어야 언어별 초안을 비교할 수 있다 (step03 에서 분류 결과가 Spring 과 같았던 것처럼).

### 7. 기존 주문 시스템은 조회 전용

`app/order/` 는 "기존 주문 시스템" 자리다. AI 기능은 `OrderService` 로 **읽기만** 한다 (쓰기 함수 없음). 주문번호는 `IDENTITY` 가 아니라 기존 시스템 번호를 그대로 쓴다.

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092
curl -s -X POST localhost:8092/assistant/tickets/1/draft | python3 -m json.tool --no-ensure-ascii   # orderFacts 확인
curl -s -X POST localhost:8092/assistant/tickets/2/draft | python3 -m json.tool --no-ensure-ascii   # 로그인 문의: orderFacts []
python -m pytest tests/test_order_facts.py tests/test_assistant_api.py
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT * FROM support_py.customer_order ORDER BY id"
```

## 실제로 돌려본 결과 (2026-12-03)

qwen2.5:7b (Ollama), PC 부하 매우 높음 (다른 작업과 Ollama 공유) — 이번 실행만 `LOCAL_LLM_TIMEOUT=900`.

| 문의 | 방식 | orderFacts (코드가 계산) | 토큰 in/out | 시간 |
| --- | --- | --- | --- | --- |
| 1 상품 못 받음 | `POST .../draft` | 주문 1001: 결제 후 12일째 미출고 → **배송비 없이 주문 취소 가능** / 주문 1002: 수령 60일째 → 하자 환불 기간(30일)도 지남, 담당자 확인 | **362** / 341 | 224.6s (LLM 206.9s) |
| 2 로그인 오류 | `POST .../draft/stream` | (없음 — 주문 관련 문의 아님) | **249** / 184 | TTFT 58.0s, 전체 116.1s, 조각 178개 |

- ✅ `orderFacts` 두 문장이 Spring step04 실측과 **글자까지 같다**. 입력 토큰도 Spring 과 같다 (문의 1 = 362, 문의 2 = 249) → 같은 system·`<orders>`·`<ticket>` 프롬프트가 LLM 에 갔다는 증거.
- ✅ 문의 1 초안이 코드가 계산한 사실을 그대로 썼다: "주문일로부터 12일이 지났음에도 … 주문 취소가 가능하나, 배송비는 무료로 처리됩니다", "주문번호 1002 의 경우 … 수령 후 60일이 지났으므로, 환불 조건이 만족되지 않았습니다. 단, 예외적인 사항이 있다면 담당자에게 문의". 날짜를 다시 계산하지 않았다.
- ✅ 문의 2 는 주문을 조회하지 않았고(입력 토큰 249 = `<orders>` 없음), 초안에 배송 안내가 섞이지 않았다. 스트림을 브라우저 규칙(`data:` 뒤 공백 **한 칸만** 지움)으로 이어 붙이니 띄어쓰기가 자연스러웠다 (앞 공백 조각 67개, 이중 공백 0개).
- ⚠️ 남은 문제 (Spring 과 같다 → step07·08): 문의 1 끝의 `[고객센터]` 자리표시자, "고객센터로 문의주시면" 같은 막연한 절차, 문의 2 는 "비밀번호 찾기" 안내 없이 "비밀번호가 정확한지 확인" 만 → 규정 문서 검색(RAG, step07)이 없어서.
- `support_py.customer_order` 생성 + 샘플 3건 (1002 의 `delivered_at` = 2026-10-04) 확인.

## 실습 과제

- [ ] 연습장(`python/practice`) step04: 주문 사실 업무 규칙 (`python -m pytest tests/test_step04_order_facts.py` 초록 5개)
- [ ] 규정 변경 연습: "무료 취소 7일 → 5일" 로 바꾸면 고칠 곳은? (상수 + 테스트, 프롬프트는 그대로)
- [ ] 같은 문의 1 을 Spring(:8090)·Python(:8092) 에서 초안 → `orderFacts` 가 글자까지 같은가? 초안은?
- [ ] (비교) 같은 기능을 Tool Calling 으로 짜 보고(LLM 이 `get_customer_orders` 를 고르게) 05 처럼 실패 유형 기록

## 다음

→ [Step 05](step05-mcp-server.md). 이 앱의 문의·주문 조회를 MCP 서버로 노출
