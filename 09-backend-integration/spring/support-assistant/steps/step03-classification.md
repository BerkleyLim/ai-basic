# Step 03. 문의 자동 분류 (구조화 출력 → DB 저장)

> 목표: 문의가 들어오면 **카테고리 · 긴급도 · 근거**를 LLM 이 JSON 으로 정하고, 백엔드가 검증해서 DB 에 저장한다. 상담원 화면의 배지·필터·우선순위의 재료.
> 선행: [step02](step02-sse-streaming.md), Python [`01-llm-api/03_structured.py`](../../../../01-llm-api/03_structured.py), 설계서 [08 DESIGN.md](../../../../08-integration/DESIGN.md)
> 실습: [연습장(`spring/practice`) step03](../../practice/README.md) (분류 JSON 검증기, 테스트 5개)

> 📌 노트 인용 — [보충 설명](../../../../docs/notes/rag-support-assistant.md#보충-설명)
>
> 상담원이 수정한 내용은 나중에 **평가셋**으로 쓸 수 있다.
>
> → 분류 결과에 **어떤 모델이** 분류했는지 같이 남겨 두면, 모델을 바꾼 뒤 같은 문의로 비교할 수 있다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    API["POST /assistant/tickets/{id}/classify"] --> S["ClassificationService"]
    S -- "① 짧은 readOnly tx" --> T["TicketService.get"]
    S -- "② tx 밖" --> L{{"LlmClient.generate<br/>+ JSON 스키마"}}
    L -- "response_format=json_schema" --> OL["Ollama / vLLM<br/>(스키마대로만 생성)"]
    S -- "③ 다시 검증" --> P["ClassificationParser"]
    S -- "④ 짧은 쓰기 tx<br/>(TransactionTemplate)" --> DB[("support.ticket_classification<br/>(옆 테이블, ticket 은 그대로)")]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,L,P,DB done
```

### 클래스 / ERD

```mermaid
classDiagram
    direction LR
    class ClassificationService {
        +classify(ticketId) ClassificationDto
        +get(ticketId) ClassificationDto
        SCHEMA : JSON 스키마 (enum)
    }
    class ClassificationParser {
        +parse(String) Result
        코드블록 제거 · 대소문자/한국어 매핑 · OTHER 대체 · reason 필수
    }
    class TicketClassification {
        <<Entity support.ticket_classification>>
        Long ticketId (unique)
        TicketCategory category
        Urgency urgency
        String reason
        String model
        LocalDateTime classifiedAt
    }
    class TicketCategory { <<enum>> REFUND DELIVERY ACCOUNT ORDER PAYMENT OTHER }
    class Urgency { <<enum>> HIGH NORMAL LOW }
    ClassificationService --> ClassificationParser
    ClassificationService --> TicketClassification
    TicketClassification --> TicketCategory
    TicketClassification --> Urgency
```

## 추가 / 변경한 파일

| 파일 | 역할 | Python 대응 |
| --- | --- | --- |
| `ai/LlmClient.java` | `LlmRequest` 에 선택 필드 `jsonSchema` (기존 2인자 생성자 유지 → 다른 코드 안 바뀜) | |
| `ai/local/OpenAiCompatibleLlmClient.java` | 스키마가 있으면 `response_format: {type: json_schema, ...}` 전송 (`@JsonInclude(NON_NULL)` 로 없으면 안 보냄) | `03_structured.py` |
| `assistant/classify/TicketCategory`, `Urgency` | 고를 수 있는 값 = 스키마의 `enum` | Pydantic `Literal` |
| `assistant/classify/ClassificationParser.java` | LLM JSON → 검증된 결과 (순수 함수) | Pydantic 검증 |
| `assistant/classify/TicketClassification(+Repository)` | `support.ticket_classification` 옆 테이블, 문의당 최신 1건 | |
| `assistant/classify/ClassificationService.java` | 조회 → LLM(tx 밖) → 검증 → 저장(`TransactionTemplate`) | |
| `assistant/AssistantController.java` | `POST /tickets/{id}/classify`, `GET /tickets/{id}/classification` | |
| `test/.../ClassificationParserTest.java` | 검증기 테스트 4개 | |

## 핵심 포인트

### 1. 스키마로 생성을 묶고, 그래도 다시 검증한다

Ollama·vLLM 은 `response_format=json_schema` 를 받으면 **문법 기반 디코딩**으로 스키마에 맞는 토큰만 생성한다. 그래도 백엔드 검증은 빼지 않는다 — 스키마를 지원하지 않는 서빙 엔진, 모델 교체, Claude 비교 모드(이 구현은 스키마를 안 보냄)에서는 자유 텍스트가 온다.

### 2. 검증기는 "관대하게 받고, 쓸 수 없으면 422"

| 들어온 것 | 처리 |
| --- | --- |
| ```` ```json {...} ``` ```` | 코드 블록 벗김 |
| `"refund"`, `"배송 문의"`, `"긴급"` | enum 매핑 |
| 목록에 없는 카테고리 | `OTHER` (분류 실패로 막지 않음) |
| JSON 아님, `reason` 없음 | `AiResponseException` → **422** |

### 3. 트랜잭션 경계를 코드로 드러낸다

```java
TicketDto.Response ticket = ticketService.get(ticketId);          // 짧은 readOnly tx
LlmResult result = llmClient.generate(...);                       // tx 밖 (수십 초)
var parsed = parser.parse(result.text());
tx.execute(status -> repository.save(...));                       // 짧은 쓰기 tx
```

같은 클래스의 `@Transactional` 메서드를 부르면(self-invocation) **프록시를 안 거쳐 트랜잭션이 안 걸린다**. 그래서 `TransactionTemplate` 로 경계를 명시했다.

### 4. 기존 도메인은 건드리지 않고 옆 테이블

`support.ticket` 에 컬럼을 추가하지 않았다. 분류는 AI 기능이고, 다시 돌리면 바뀌고, 모델 정보도 같이 남겨야 하니 **별도 테이블**(`ticket_id` unique)이 맞다. 기존 서비스 코드·테이블에 영향 없음.

## 실행 & 확인

```bash
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun
curl -s -X POST localhost:8090/assistant/tickets/1/classify | python3 -m json.tool --no-ensure-ascii
curl -s localhost:8090/assistant/tickets/1/classification          # 저장된 결과 (LLM 안 부름)
./gradlew test --tests "*ClassificationParserTest"
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT ticket_id, category, urgency, model FROM support.ticket_classification"
```

## 실제로 돌려본 결과 (2026-12-03, qwen2.5:7b, PC 부하 매우 높음)

| 문의 | category | urgency | reason | 시간 |
| --- | --- | --- | --- | --- |
| 1 환불 (10일째 미수령) | REFUND | HIGH | "주문 후 10일이 지나서도 상품을 받지 못했으므로 환불을 요청" | 94s (첫 호출) |
| 2 로그인 오류 | ACCOUNT | **NORMAL** | "비밀번호 관련 문제로 계정 설정 문의" | 22s |
| 3 단체 주문 | ORDER | NORMAL | "단체 주문 문의로 일반적인 문의 사항" | 15s |

- ✅ 스키마 덕분에 세 번 모두 바로 해석 가능한 JSON (파서 실패 0), 출력 토큰 35~55개
- ✅ `GET .../classification` 는 저장된 값 (LLM 안 부름), 없는 문의 404
- ✅ Hibernate 가 `support.ticket_classification` 을 만들고 `ticket_id` unique 제약
- ⚠️ 문의 2: 프롬프트에 "서비스를 못 씀 = HIGH" 라고 했는데 NORMAL. 카테고리는 쉽지만 **긴급도는 판단**이라 흔들린다 → 분류도 06 처럼 **평가셋**(문의 + 기대 분류)을 만들어 모델·프롬프트 변경 때 비교한다.

## 실습 과제

- [ ] 연습장(`spring/practice`) step03: 분류 JSON 검증기 (`./gradlew test --tests "*step03*"` 초록 5개)
- [ ] 문의 10개로 분류 평가셋 만들기 → 카테고리 정확도, 긴급도 일치율
- [ ] `response_format` 없이(스키마 null) 같은 요청 → 몇 번이나 코드 블록·설명 문장이 섞이나
- [ ] (프론트) 문의 목록에 카테고리·긴급도 배지, HIGH 우선 정렬

## 다음

→ Step 04. 주문 조회를 붙인 정확한 초안 (DESIGN.md: **워크플로**로, 검색어에 주문 상태)
