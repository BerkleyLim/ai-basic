# Step 03 (Python). 문의 자동 분류 (구조화 출력 → 검증 → 옆 테이블)

> 목표: **카테고리 · 긴급도 · 근거**를 LLM 이 JSON 스키마대로 만들고, 백엔드가 다시 검증해서 옆 테이블에 저장한다. 설계·프롬프트·스키마는 [Spring step03](../../../spring/support-assistant/steps/step03-classification.md) 과 같다.
> Python 판에서 달라지는 점: `TransactionTemplate` 대신 `with conn.transaction():`, JPA 대신 `INSERT ... ON CONFLICT` 한 문장, `StrEnum`.
> 선행: [step02](step02-sse-streaming.md), [`01-llm-api/03_structured.py`](../../../../01-llm-api/03_structured.py) · 실습: [연습장 step03](../../practice/README.md) (분류 JSON 검증기, 테스트 5개)

> 📌 노트 인용 — [보충 설명](../../../../docs/notes/rag-support-assistant.md#보충-설명)
>
> 상담원이 수정한 내용은 나중에 **평가셋**으로 쓸 수 있다.
>
> → 분류 결과에 **어떤 모델이** 분류했는지 같이 남긴다. 모델을 바꾼 뒤 같은 문의로 비교할 수 있다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    API["POST /assistant/tickets/{id}/classify"] --> S["ClassificationService"]
    S -- "① 연결 짧게" --> T["TicketService.get"]
    S -- "② 연결 없이" --> L{{"LlmClient.generate<br/>+ json_schema"}}
    L -- "response_format=json_schema" --> OL["Ollama / vLLM<br/>(스키마대로만 생성)"]
    S -- "③ 다시 검증" --> P["classify/parser.py"]
    S -- "④ with conn.transaction()<br/>INSERT ... ON CONFLICT" --> DB[("support_py.ticket_classification<br/>(옆 테이블, ticket 은 그대로)")]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,S,L,P,DB done
```

### 구조 / 테이블

```mermaid
classDiagram
    direction LR
    class ClassificationService {
        +classify(ticket_id) ClassificationResponse
        +get(ticket_id) ClassificationResponse
        SCHEMA : JSON 스키마 (enum)
    }
    class parser {
        <<module, 순수 함수>>
        parse(text) ClassificationResult
        strip_code_fence / category / urgency
    }
    class repository {
        <<module, SQL>>
        init_schema / upsert / find_by_ticket_id
    }
    class ClassificationResponse {
        <<Pydantic>>
        ticketId, category, urgency, reason, model, classifiedAt
    }
    class TicketCategory { <<StrEnum>> REFUND DELIVERY ACCOUNT ORDER PAYMENT OTHER }
    class Urgency { <<StrEnum>> HIGH NORMAL LOW }
    ClassificationService --> parser
    ClassificationService --> repository
    ClassificationService ..> ClassificationResponse
    ClassificationResponse --> TicketCategory
    ClassificationResponse --> Urgency
```

```mermaid
erDiagram
    TICKET_CLASSIFICATION {
        bigint id PK "IDENTITY"
        bigint ticket_id "NOT NULL UNIQUE (문의당 최신 1건)"
        varchar category "REFUND ... OTHER"
        varchar urgency "HIGH / NORMAL / LOW"
        text reason "근거 한 문장"
        varchar model "어떤 모델이 분류했나"
        timestamp classified_at
    }
```

## 흐름

```python
ticket = self._tickets.get(ticket_id)                                    # 1 연결 짧게
result = self._llm.generate(LlmRequest(SYSTEM_PROMPT, ..., json_schema=SCHEMA))   # 2 연결 없이 (수십 초)
parsed = parser.parse(result.text)                                       # 3 다시 검증 (깨지면 422)
with self._db.connection() as conn, conn.transaction():                  # 4 짧은 쓰기 트랜잭션
    row = repository.upsert(conn, ticket_id, ...)
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/ai/llm_client.py` | `LlmRequest.json_schema` (기본값 None → 기존 호출 안 바뀜) | `LlmRequest` 3인자 |
| `app/ai/openai_compatible.py` | 스키마가 있으면 `response_format: {type: json_schema, ...}` (없으면 키 자체를 안 보냄) | `@JsonInclude(NON_NULL)` |
| `app/assistant/classify/models.py` | `TicketCategory`, `Urgency` (`StrEnum`), `ClassificationResponse` | enum 2개, `ClassificationDto` |
| `app/assistant/classify/parser.py` | LLM JSON → 검증된 결과 (순수 함수) | `ClassificationParser` |
| `app/assistant/classify/repository.py` | 옆 테이블 DDL, upsert, 조회 | `TicketClassification` + Repository |
| `app/assistant/classify/service.py` | 조회 → LLM → 검증 → 저장 | `ClassificationService` |
| `app/assistant/router.py` | `POST /tickets/{id}/classify`, `GET /tickets/{id}/classification` | `AssistantController` |
| `tests/test_classification_parser.py` | 검증기 테스트 (Spring 4개 + 배열 JSON 케이스) | `ClassificationParserTest` |

## 핵심 포인트

### 1. 트랜잭션 경계가 원래 코드에 보인다

Spring 은 같은 클래스 안 `@Transactional` 메서드 호출(self-invocation)이 프록시를 안 거쳐서 `TransactionTemplate` 로 경계를 명시했다. Python 에는 프록시도 어노테이션도 없다. **`with conn.transaction():` 블록 = 트랜잭션** 이라 LLM 호출이 그 안에 들어갔는지 눈으로 바로 보인다.

### 2. upsert 한 문장 — 조회 후 저장 대신

```sql
INSERT INTO support_py.ticket_classification (...) VALUES (...)
ON CONFLICT (ticket_id) DO UPDATE SET category = EXCLUDED.category, ... RETURNING *
```

JPA 의 "findByTicketId → 없으면 new → save" 는 조회와 저장 사이에 다른 요청이 끼면 unique 위반이 날 수 있다. PostgreSQL `ON CONFLICT` 는 한 문장이라 그 틈이 없다.

### 3. 검증기는 Pydantic 이 아니라 손으로 — 일부러

Pydantic 으로 `model_validate_json` 하면 enum 밖의 값("환불", "refund")은 바로 실패한다. "관대하게 받고, 쓸 수 없을 때만 422" 를 하려면 어차피 validator 를 따로 써야 해서, Spring 과 같은 모양(코드 블록 벗기기 → JSON → reason 필수 → 매핑)으로 썼다. 매핑 규칙은 Spring 과 같다:

| 들어온 것 | 처리 |
| --- | --- |
| ```` ```json {...} ``` ```` | 코드 블록 벗김 |
| `"refund"`, `"배송 문의"`, `"긴급"` | enum 매핑 |
| 목록에 없는 카테고리 / 긴급도 | `OTHER` / `NORMAL` |
| JSON 아님, JSON 이지만 객체 아님(`["REFUND"]`), `reason` 없음 | `AiResponseError` → **422** |

### 4. 기존 테이블은 그대로

`support_py.ticket` 에 컬럼을 추가하지 않았다. 분류는 다시 돌리면 바뀌고 모델 정보도 남겨야 하는 **AI 결과**라 옆 테이블. `ticket/` 패키지는 분류의 존재를 모른다.

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092
curl -s -X POST localhost:8092/assistant/tickets/1/classify | python3 -m json.tool --no-ensure-ascii
curl -s localhost:8092/assistant/tickets/1/classification          # 저장된 결과 (LLM 안 부름)
python -m pytest tests/test_classification_parser.py
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT ticket_id, category, urgency, model FROM support_py.ticket_classification"
```

## 실제로 돌려본 결과 (2026-12-03, qwen2.5:7b, PC 부하 매우 높음 — 다른 작업과 Ollama 공유)

| 문의 | category | urgency | reason | 시간 (curl / LLM) | 출력 토큰 |
| --- | --- | --- | --- | --- | --- |
| 1 환불 (10일째 미수령) | REFUND | HIGH | "고객이 주문한 상품 수령 불가로 인한 환불 문의이며, 지연 사유가 포함되어 있어 긴급성 높음." | 67.6초 / 64.4초 | 63 |
| 2 로그인 오류 | ACCOUNT | **NORMAL** | "비밀번호 관련 계정 문제를 문의한 것으로 보여서 ACCOUNT 카테고리에 분류하였습니다." | 47.5초 / 45.9초 | 49 |
| 3 단체 주문 | ORDER | NORMAL | "단체 주문 관련 질문으로, 즉시 해결되지 않아도 됩니다." | 30.9초 / 24.3초 | 41 |

- ✅ 스키마 덕분에 세 번 모두 바로 해석되는 JSON (파서 실패 0). **Spring 판과 카테고리·긴급도가 세 건 모두 같다** (같은 모델·프롬프트·스키마).
- ✅ 분류 전 `GET .../classification` → 404 "분류 결과가 없습니다. ticketId=1", 분류 후 → 저장된 값 (LLM 안 부름), `POST /assistant/tickets/999/classify` → 404 (LLM 안 부름)
- ✅ `support_py.ticket_classification` 생성 (`ticket_id` UNIQUE), `classifiedAt` 은 앱 로컬 시각
- ⚠️ 문의 2: Spring 판과 똑같이 "로그인이 안 됨 = 서비스를 못 씀" 인데 NORMAL. 언어를 바꿔도 같은 실수 → 문제는 코드가 아니라 **모델·프롬프트** 쪽이고, 평가셋으로 잡아야 한다는 Spring 판 결론이 재확인됐다.

## 실습 과제

- [ ] 연습장(`python/practice`) step03: 분류 JSON 검증기 (`python -m pytest tests/test_step03_classification_parser.py` 초록 5개)
- [ ] 같은 문의를 Spring(:8090)·Python(:8092) 양쪽에서 분류 → 결과가 같은가? (같은 모델·프롬프트·스키마라도 샘플링 때문에 다를 수 있다)
- [ ] `json_schema=None` 으로 같은 요청 → 코드 블록·설명 문장이 섞이는지, 파서가 받아 주는지
- [ ] 문의 10개로 분류 평가셋 만들기 → 카테고리 정확도, 긴급도 일치율

## 다음

→ [Step 04](step04-order-facts.md). 주문 조회를 붙인 정확한 초안 (DESIGN.md: **워크플로**로, 업무 규칙은 코드로)
