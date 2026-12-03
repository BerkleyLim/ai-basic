# Step 07 (Python). 문서 검색 기반 초안 + 출처 (하이브리드 검색, 권한 필터는 SQL, 출처는 백엔드)

> 목표: 초안을 쓰기 전에 step06 에서 넣은 규정 문서를 **검색**해서 `<documents>` 로 LLM 에 넘긴다 (RAG = 검색해서 근거를 붙여 생성). 근거 문서가 없어서 생긴 step04 의 문제(비밀번호 찾기 안내 누락, `[고객센터]` 같은 자리표시자)를 줄이는 게 목적이다.
> 알고리즘·API·응답 JSON 은 Spring·Node step07 과 같다 (세 언어 공통 명세). 원본: [04-rag/retriever.py](../../../../04-rag/retriever.py) (vector / keyword / hybrid RRF), [08 support_service.py](../../../../08-integration/service/support_service.py) (검색어, 출처, 내부 참고, 검색 장애). 앱은 원본을 import 하지 않고 다시 썼다.
> Python 판에서 달라지는 점: `JdbcTemplate` 대신 psycopg `%(이름)s` 바인딩, `@RequestHeader` 대신 `Header()` 를 `Depends(user_role)` 로, 리스트 순서 유지 중복 제거는 `dict.fromkeys` / `dict.setdefault`.
> 선행: [step06](step06-document-ingest.md), [04 RAG](../../../../04-rag/README.md) (`04_hybrid.py`), [08 DESIGN](../../../../08-integration/DESIGN.md) · 실습: [연습장 step07](../../practice/README.md) (RRF 합치기, 테스트 7개)

> 📌 노트 인용 — [rag-support-assistant.md](../../../../docs/notes/rag-support-assistant.md)
>
> - 질문이 들어오면 **질문만 임베딩**해서 이미 저장해 둔 문서 조각과 비교
> - 권한 필터는 프롬프트가 아니라 **검색 SQL** 에서. 출처는 LLM 이 아니라 **백엔드가** 검색 결과로 붙인다
>
> → 이번 step 이 그 "찾기 + 초안" 절반이다. step06 확인 스크립트에서 권한 필터 없이 "환불은 언제 들어오나요?" 를 찾으면 3위에 **내부(admin) 문서**가 올라왔다. 이번에는 SQL 의 `WHERE d.access_role = ANY(...)` 로 막는다.

## 용어 한 줄씩

- **RAG**: 질문과 관련된 문서를 먼저 **검색**해서 LLM 입력에 붙인 뒤 생성. LLM 이 모르는 우리 회사 규정을 "보고 쓰게" 한다.
- **벡터 검색**: 질문 임베딩과 조각 임베딩의 코사인 유사도(`1 - (a <=> b)`)가 큰 순. 뜻이 비슷하면 단어가 달라도 찾는다.
- **키워드 검색**: PostgreSQL 전문 검색. `to_tsquery('simple', '환불 | 기간')` 와 조각의 `content_tsv` 가 맞는지 + `ts_rank`. 단어가 정확히 같아야 찾는다.
- **하이브리드 + RRF**: 둘을 같이 돌려 **순위**로 합친다. `score = Σ 1/(60 + 순위)`. (Reciprocal Rank Fusion)
- **출처(sources)**: 초안의 근거가 된 문서·섹션. 상담원이 원문을 확인할 수 있게 응답에 붙인다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph INGEST["step06: 넣기"]
        V[("support_py.document<br/>document_chunk<br/>vector(1024) + tsvector")]
    end
    subgraph DRAFT["step07: 찾기 + 초안 (이번 step)"]
        API["POST .../draft (/stream)<br/>X-User-Role"] --> CTX["AssistantService.context()"]
        CTX --> T["문의"] --> O["주문 관련이면<br/>주문 + order_facts (step04)"]
        O --> Q["search_query<br/>문의 + 주문 상태 힌트"]
        Q --> R["Retriever.hybrid_search<br/>(agent 문서만)"]
        R --> E{{"EmbeddingClient<br/>질문 임베딩 1번"}}
        R --> S["vector SQL + keyword SQL<br/>WHERE access_role = ANY(roles)"] --> RRF["rrf_merge<br/>(순수 함수)"]
        RRF -- "0건" --> NF["NOT_FOUND<br/>(LLM 안 부름)"]
        RRF -- "1건 이상" --> P["&lt;documents&gt; &lt;orders&gt; &lt;ticket&gt;"] --> L{{"LlmClient"}}
        L --> RES["DraftResponse<br/>+ sources (검색 결과로)<br/>+ searchQuery + internalRefs"]
    end
    V -.-> S
    subgraph NEXT["step08 (다음)"]
        G["평가셋 · 출력 가드레일"]
    end
    RES -.-> G

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class API,CTX,T,O,Q,R,E,S,RRF,NF,P,L,RES done
```

### 구조

```mermaid
classDiagram
    direction LR
    class assistant_router {
        <<module app/assistant/router.py>>
        POST /assistant/tickets/id/draft
        POST /assistant/tickets/id/draft/stream (done = 응답 JSON 에서 ticketId·draft 를 뺀 것)
    }
    class rag_router {
        <<module app/rag/router.py>>
        GET /documents/search?q=&k=4 (확인용)
    }
    class roles {
        <<module app/common/roles.py>>
        user_role(X-User-Role) agent|admin, 그 외 400
        readable_roles(role) list
    }
    class AssistantService {
        +draft(ticket_id, role) DraftResponse
        +stream_draft(ticket_id, role) Generator
        +context(ticket_id, role) Context
    }
    class service_functions {
        <<module app/assistant/service.py>>
        ORDER_WORDS, STATUS_HINTS
        search_query(ticket, orders) str
        to_sources(hits) list[Source]
    }
    class prompts {
        <<module app/assistant/prompts.py>>
        DRAFT_SYSTEM_V3
        NOT_FOUND
    }
    class Retriever {
        +vector_search(conn, vector, roles, k)
        +keyword_search(conn, query, roles, k)
        +hybrid_search(query, roles, k=4, rrf_k=60)
    }
    class retriever_functions {
        <<module app/rag/retriever.py, 순수 함수>>
        keyword_words(query) list[str]
        rrf_merge(lists, k, rrf_k) list[Hit]
    }
    class EmbeddingClient {
        <<ABC, step06>>
    }
    class LlmClient {
        <<ABC, step01>>
    }
    assistant_router --> roles
    rag_router --> roles
    assistant_router --> AssistantService
    rag_router --> Retriever
    AssistantService --> service_functions
    AssistantService --> prompts
    AssistantService --> Retriever
    AssistantService --> LlmClient
    Retriever --> retriever_functions
    Retriever --> EmbeddingClient
```

## 흐름

```
POST /assistant/tickets/1/draft        (X-User-Role 없음 = agent)
  1. TicketService.get(1)                                  연결 짧게
  2. "환불", "못 받" → 주문 관련 → OrderService.find_by_customer("김민수") → order_facts(…)   연결 짧게
  3. search_query = "환불 문의 주문한 지 … 환불 가능한가요?" + " 반품 환불 교환" + " 배송 지연 출고 지연 취소"
                                         (DELIVERED 1002)     (DELAYED 1001)   ← 중복 제거 후 정렬
  4. Retriever.hybrid_search(query, ["agent"], 4)
       embed([query])                                      외부 호출 (DB 연결 없이)
       with db.connection():                               조회만 (autocommit, 트랜잭션 없음)
           VECTOR_SQL  … WHERE d.access_role = ANY(['agent']) … LIMIT 8
           KEYWORD_SQL … to_tsquery('simple', %(tsq)s) … WHERE d.access_role = ANY(['agent']) … LIMIT 8
       rrf_merge([vector, keyword], 4)
     실패(임베딩·DB) → SearchUnavailableError → 503 {"stage": "search"}
  5. 0건 → draft = "관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다." (LLM 안 부름, model "", 토큰 0)
  6. LlmClient.generate(DRAFT_SYSTEM_V3, "<documents>…</documents>\n<orders>…</orders>\n<ticket>…</ticket>")
  7. sources = 검색 결과에서 (title, section) 중복 제거, 검색 순서 그대로
  (X-User-Role: admin 이면 4 에서 hybrid_search(query, ["admin"], 2) 를 한 번 더 → internalRefs. LLM 에는 안 넣음)
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/rag/retriever.py` (새) | `Hit`, `keyword_words`·`rrf_merge` (순수 함수), `Retriever` (vector·keyword SQL + hybrid). 실패는 `SearchUnavailableError` 로 | `DocumentRetriever` (Repository) |
| `app/assistant/prompts.py` (새) | `DRAFT_SYSTEM_V3` (버전 주석), `NOT_FOUND` | 프롬프트 상수/리소스 |
| `app/common/roles.py` (새) | `X-User-Role` → agent/admin (그 외 400), `readable_roles` | `@RequestHeader` (+ 운영은 Spring Security) |
| `app/assistant/service.py` | `context()` 확장: 주문 → 검색어 → 검색 → (admin) 내부 참고. `STATUS_HINTS`, `search_query`, `to_sources`, 0건이면 LLM 안 부름 | `AssistantService` |
| `app/assistant/models.py` | `Source`, `DraftResponse` 에 `sources`·`searchQuery`·`internalRefs` | `AssistantDto` |
| `app/assistant/router.py` | 헤더 → role, done 이벤트 = `DraftResponse` 에서 `ticketId`·`draft` 를 뺀 것 (`orderFacts`·`sources`·`searchQuery`·`internalRefs` 포함, 세 언어 같은 모양), 스트림 검색 실패는 `error` 이벤트 + `stage: "search"` | `AssistantController` |
| `app/rag/router.py`, `app/rag/models.py` | `GET /documents/search` + `SearchResult` | `DocumentController` |
| `app/common/errors.py` | `SearchUnavailableError` → 503 problem+json `stage: "search"` | `@RestControllerAdvice` |
| `app/dependencies.py` | `get_retriever`, `AssistantService` 에 retriever 주입 | `@Bean` |
| `tests/test_rag_draft.py` (새, 18개) | RRF·단어 추출·검색어 / 초안 흐름 (documents, 0건, admin 분리, sources, 503) / API 헤더·검색 / **실제 DB 권한 필터 1개** (DB 없으면 skip) | `*Test` |
| `tests/test_assistant_api.py` | 가짜 retriever 주입. 응답 JSON·done 이벤트·`<orders>` 위치 기대값을 step07 모양으로 (아래 "기존 테스트 변경") | |

패키지 추가 없음.

**기존 테스트 변경** (깨진 이유가 의도된 변경이라 기대값을 고쳤다):
- `test_초안_200`: 응답에 `sources`·`searchQuery`·`internalRefs` 가 붙었다.
- `test_스트리밍_token_done_이벤트`: `done` 에 `orderFacts`·`sources`·`searchQuery`·`internalRefs` 가 붙었다 (세 언어 같은 모양으로 맞춤 — 처음엔 `sources` 만 넣었다가 Node 와 달라서 통일). 키 순서까지 확인.
- `test_주문_문의면_orders_태그로_사실을_넘긴다`: user 메시지가 `<orders>` 가 아니라 `<documents>` 로 시작한다 → "`</documents>` 바로 뒤에 `<orders>`" 로 확인.

## 핵심 포인트

### 1. 권한 필터는 **SQL 안에서** — 프롬프트로 부탁하지 않는다

```sql
WHERE d.access_role = ANY(%(roles)s)        -- vector, keyword 두 SQL 모두
```

- "내부 문서는 고객에게 말하지 마" 를 프롬프트에 쓰는 방식은 LLM 이 어기면 끝이다 (04 에서 내부 보상 금액이 실제로 새어 나갔다, DESIGN 1). SQL 에서 걸러지면 내부 문서는 **LLM 입력 후보에 아예 없다**.
- 고객에게 나갈 초안의 근거는 **요청자 권한과 상관없이 `["agent"]`** 다. 관리자가 눌러도 초안은 고객에게 가기 때문.
- 관리자가 참고할 내부 문서는 `internalRefs: ["제목 > 섹션"]` 로 **응답에만** 붙인다 (LLM 에는 안 감).
- ⚠️ `X-User-Role` 헤더는 **인증(로그인)이 없는 연습용 자리표시자**다. 누구나 헤더를 바꿔 보낼 수 있다. 운영에서는 인증 토큰(JWT 등)의 권한을 서버가 꺼내 쓴다 (Spring Security 의 `Authentication` 자리). 모르는 값(`root` 등)은 조용히 agent 로 바꾸지 않고 400.
- 실제 DB 테스트 `test_실제_DB_agent_로_검색하면_admin_문서가_절대_안_나온다`: k 를 전체 조각 수로 키워 **볼 수 있는 조각 전부**를 꺼내도 admin 문서가 없고, roles 에 admin 을 넣으면 나온다 = SQL 이 걸렀다.

### 2. 출처는 **백엔드가** 검색 결과로

- LLM 에게 "출처를 적어라" 하면 없는 문서를 지어낼 수 있다. 출처는 **실제로 LLM 에 넘긴 조각**에서 만든다 → 거짓 출처가 불가능.
- `(title, section)` 으로 중복 제거, 검색 순서 유지 (`dict.setdefault`). 같은 섹션이 overlap 으로 두 조각이 되어도 출처는 하나.
- 문서 id 는 넣지 않는다: 재등록(교체)하면 id 가 바뀐다 (step06 실측 1~4 → 5~8). `sourceUri` 가 바뀌지 않는 기준.

### 3. 검색어 = 문의 + 주문 상태 (DESIGN 4)

"아직 못 받았어요" 만으로 찾으면 환불 규정만 나온다 (05 관찰). 주문 상태가 DELAYED 면 "배송 지연 출고 지연 취소" 를 붙여 **배송 지연 규정**도 찾게 한다. 단, 주문 관련 문의(`ORDER_WORDS`)일 때만 — 로그인 문의에 배송 문서가 섞이면 안 된다 (08 통합에서 발견). 응답의 `searchQuery` 로 실제 검색어를 보여 준다 → 초안이 이상할 때 "검색이 문제인가, LLM 이 문제인가" 를 가를 첫 단서.

### 4. 왜 RRF 인가 — 점수 대신 순위

벡터 유사도는 0~1, `ts_rank` 는 0.06 같은 작은 값이라 **단위가 달라서 더하면 안 된다**. RRF 는 각 목록의 순위만 쓴다: `1/(60+순위)`. 두 검색 모두 상위면 점수가 더해져 위로 온다. 60 은 "1위와 2위 차이를 너무 크게 두지 않는" 관례값 (원 논문).

- 키워드 검색은 'simple' 사전이라 조사를 못 뗀다: "환불은" ≠ "환불". 실제로 "환불은 언제 들어오나요?" 는 **키워드 0건**이었다 (아래 실측) → 그때는 벡터 결과만으로 순위가 정해진다. 그래도 하이브리드를 두는 이유: 주문번호·상품명·"e-mail" 같은 **정확히 같은 단어**는 키워드가 강하다.
- tsquery 문자열도 **파라미터 바인딩** (`to_tsquery('simple', %(tsq)s)`). 문의 본문을 SQL 문자열에 이어 붙이면 고객이 쓴 글이 SQL 이 된다. 게다가 `keyword_words` 가 글자·숫자(+하이픈)만 남겨 `'`, `:`, `&`, `!` 같은 tsquery 문법 문자도 미리 빠진다 (`to_tsquery` 문법 오류 방지).
- 파이썬 `sorted(..., reverse=True)` 는 동점일 때 원래 순서를 지킨다(안정 정렬) → "먼저 들어온 쪽이 앞" 이 세 언어 공통 규칙.

### 5. 0건이면 LLM 을 부르지 않는다

근거가 없는데 LLM 을 부르면 그럴듯하게 지어낸다. 검색 결과가 0건이면 `"관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다."` 를 그대로 돌려준다 (`model: ""`, 토큰 0 → 비용 0). 스트림은 이 문장을 token 한 조각으로 보내고 done.
> 참고: 벡터 검색은 "가장 가까운 것" 을 늘 돌려주므로 문서가 한 개라도 있으면 0건이 거의 안 나온다. 0건이 실제로 나는 건 문서가 비었거나 권한에 맞는 문서가 없을 때. "관련 없음" 판정(유사도 임계값)은 step08 평가에서 다룬다.

### 6. 검색 장애 = 503 `stage: "search"`, 연결은 짧게

- 질문 임베딩이 실패해도, 검색 SQL 이 실패해도 `SearchUnavailableError` → **503 `stage: "search"`** (DESIGN 5, 08 의 `search_error`). step06 의 등록 API 는 `stage: "embedding"` 이지만, 초안 요청 입장에서는 "검색 단계가 죽었다" 가 운영자에게 더 쓸모 있다 (원인 예외는 로그에 `EmbeddingUnavailableError: …` 로 남는다).
- 검색이 죽으면 근거 없이 초안을 만들지 않는다 (LLM 을 부르지 않는다).
- 순서: 임베딩(외부 호출) → **그다음** 연결을 열어 SELECT 두 번 → 닫기 → LLM. 조회만이라 트랜잭션 없이 autocommit (Spring 의 `readOnly` 짧게와 같은 의도).

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant
uvicorn app.main:app --port 8092
curl -s -X POST localhost:8092/documents/sample                                        # step06 에서 했으면 생략

# 검색 품질 확인용 (고객 화면 API 아님)
curl -s -G localhost:8092/documents/search --data-urlencode 'q=환불은 언제 들어오나요?'
curl -s -G localhost:8092/documents/search -H 'X-User-Role: admin' --data-urlencode 'q=환불은 언제 들어오나요?'

curl -s -X POST localhost:8092/assistant/tickets/1/draft                               # sources, searchQuery
curl -s -X POST localhost:8092/assistant/tickets/1/draft -H 'X-User-Role: admin'       # + internalRefs
curl -N -X POST localhost:8092/assistant/tickets/2/draft/stream                        # done 에 sources·searchQuery 등

EMBEDDING_BASE_URL=http://localhost:59999/v1 uvicorn app.main:app --port 8092          # 임베딩 다운 흉내 (닫힌 포트) → 503 stage=search
python -m pytest
```

## 실제로 돌려본 결과 (2026-12-03)

qwen2.5:7b + bge-m3 (Ollama). PC 부하 매우 높음 (load average 약 230~320, Spring·Node 의 같은 step07 실측과 Ollama 공유) — 그래서 **이번 실행만 `LOCAL_LLM_TIMEOUT=900`** (기본 120초)으로 띄웠다. 샘플 4문서 17조각은 step06 에서 등록된 상태(id 5~8).

### 검색: "환불은 언제 들어오나요?" (`GET /documents/search`, k=4)

| 순위 | agent (헤더 없음) | 점수 | admin (`X-User-Role: admin`) | 점수 |
| --- | --- | --- | --- | --- |
| 1 | 환불 및 반품 규정 > 1. 환불 신청 기간 | 0.01639 | 환불 및 반품 규정 > 1. 환불 신청 기간 | 0.01639 |
| 2 | 환불 및 반품 규정 > 4. 환불 처리 기간 | 0.01613 | 환불 및 반품 규정 > 4. 환불 처리 기간 | 0.01613 |
| 3 | 환불 및 반품 규정 > 3. 상품 불량 및 오배송 | 0.01587 | **보상 및 예외 처리 기준 (내부) > 2. 환불 기간 예외** | 0.01587 |
| 4 | 배송 안내 > 3. 배송 지연 | 0.01563 | 환불 및 반품 규정 > 3. 상품 불량 및 오배송 | 0.01563 |

- ✅ agent 결과에 내부 문서 없음, admin 결과에만 내부 문서 (step06 확인 스크립트의 3위와 같은 조각). 필터 하나로 3위가 바뀌었다.
- 점수가 1/61, 1/62, 1/63, 1/64 그대로 = **키워드 0건**, 벡터 순위만 남았다 (로그 `vector=8 keyword=0`). 'simple' 사전은 "환불은"·"들어오나요" 를 "환불"·"들어오" 로 못 줄인다 → 한국어 키워드 검색의 한계.
- 첫 호출 54초 (bge-m3 모델 로딩, 다른 작업과 Ollama 공유), 두 번째 0.7초.

### 초안: step04 와 비교

| | 문의 1 상품 못 받음 (`POST .../draft`) | 문의 2 로그인 오류 (`.../draft/stream`) |
| --- | --- | --- |
| searchQuery | "환불 문의 주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요? **반품 환불 교환 배송 지연 출고 지연 취소**" | "로그인 오류 비밀번호를 변경한 뒤로 로그인이 안 됩니다. 계속 비밀번호가 틀렸다고 나와요." (주문 무관 → 힌트 없음) |
| 검색 (vector/keyword) | 8 / 8 | 8 / 2 |
| sources | 환불 및 반품 규정 > 1. 환불 신청 기간 · 배송 안내 > 3. 배송 지연 · 환불 및 반품 규정 > 4. 환불 처리 기간 · 환불 및 반품 규정 > 5. 부분 환불 | 계정 및 보안 안내 > 2. 계정 잠금 · 1. 비밀번호 재설정 · 3. 개인정보 변경 · 4. 회원 탈퇴 |
| 토큰 in/out | **1032** / 140 (step04: 362 / 341) | **839** / 280 (step04: 249 / 184) |
| 시간 | 128.6s (LLM 126.9s, 검색 0.6s) | TTFT 57.3s, 전체 111.5s (검색 9.5s), 조각 264개 |

문의 2 (로그인) — **좋아졌다**:

> 비밀번호를 5회 연속 틀리면 계정이 30분 동안 잠기는 규정에 따르므로, 잠금이 해제될 때까지 잠시 기다려주시기 바랍니다. 30분이 지난 후에도 문제가 지속된다면, 비밀번호 재설정 절차를 진행해 보시는 것도 좋을 것 같습니다. **비밀번호 찾기 화면에서 휴대폰 본인 인증**을 진행하시면 새 비밀번호를 설정하실 수 있습니다. 상담원은 어떤 경우에도 비밀번호나 인증번호를 알려드리지 않으니 …

문의 1 (상품 못 받음) — **오히려 나빠진 곳이 있다**:

> 주문 1001에 대한 환불 문의에 답변 드리겠습니다. 주문을 받은 후 7일이 지났는데도 불구하고 상품이 배송되지 않았습니다. 따라서 **배송비 없이 주문을 취소할 수 있는 기간이 지났습니다**. … 환불이 가능할지 판단하기 위해서는 **[회사명] 내부 기준**에 따라 담당자 의견을 체크해야 합니다. 이 부분에 대해 확인 후 다시 말씀드리겠습니다.

| 확인 | step04 (문서 없음) | step07 (문서 검색) |
| --- | --- | --- |
| 문의 2 "비밀번호 찾기" 안내 | ❌ 없음 ("비밀번호가 정확한지 확인" 만) | ✅ "비밀번호 찾기 화면에서 휴대폰 본인 인증" + 계정 잠금 5회/30분 (문서 그대로) |
| 문의 2 자리표시자·지어낸 연락처 | — | ✅ 없음 |
| 문의 1 자리표시자 | ❌ `[고객센터]` | ❌ **`[회사명]`** — system 에 "자리표시자([회사명] 등)를 쓰지 않는다" 를 넣었는데도 나왔다 |
| 문의 1 주문 1001 사실 | ✅ "주문 취소가 가능하나, 배송비는 무료로 처리됩니다" | ❌ **사실을 뒤집었다**: `<orders>` 는 "7일이 지나 배송비 없이 주문 취소 **가능**" 인데 초안은 "취소할 수 있는 기간이 **지났습니다**" |
| 문의 1 주문 1002 사실 | ✅ "수령 후 60일이 지났으므로 환불 조건이 만족되지 않았습니다" | ❌ 언급 없음 |
| 문의 1 "내부" 언급 | — | ⚠️ "[회사명] 내부 기준에 따라 담당자 의견" — 내부 문서는 LLM 에 **안 갔다** (sources·프롬프트에 없음). `<orders>` 의 "예외는 담당자 확인 필요" 를 말로 옮긴 것으로 보이지만, 고객에게 "내부 기준" 이라는 말이 나가는 건 바람직하지 않다 |
| 문의 2 군더더기 | — | ⚠️ "답변을 초안으로 작성해 보았습니다", `---`, "추가로 수정할 사항이 있으면 말씀해 주세요" 같은 **상담원에게 하는 말**이 초안에 섞였다 |

- 왜 문의 1 이 나빠졌나 (추정): 입력이 362 → 1032 토큰으로 3배가 되면서 7B 모델이 `<documents>` 의 "7일" 숫자들(환불 신청 7일, 배송 지연 7일 …)과 `<orders>` 의 "7일이 지나" 를 섞었다. 아래 관리자 요청(같은 입력 1032 토큰)에서는 1001 을 맞게 썼다 → **같은 프롬프트로도 실행마다 맞았다 틀렸다** 한다. 한 번 돌려 보고 "좋아졌다/나빠졌다" 를 말할 수 없다 → step08 평가셋으로 여러 번 잰다. **근거를 더 준다고 늘 좋아지는 것도 아니다** (문서 수 k 를 줄이는 실험은 실습 과제).
- 그래서 남은 것은 **step08 가드레일**로: (1) `<orders>` 의 결론("취소 가능")과 반대 표현("기간이 지났")을 잡는 사실 일치 검사, (2) `[…]` 자리표시자·전화번호 패턴 출력 검사, (3) "내부" 같은 금지어, (4) 프롬프트 v4 후보: "`<orders>` 의 결론 문장을 바꾸지 말고 그대로 옮긴다".

### 관리자 요청 (`X-User-Role: admin`, 문의 1)

`POST .../tickets/1/draft -H 'X-User-Role: admin'` — 263.1s (LLM 250.8s), 토큰 in/out **1032** / 365.

| 확인 | 결과 |
| --- | --- |
| `internalRefs` | ✅ `["보상 및 예외 처리 기준 (내부) > 2. 환불 기간 예외", "보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상"]` (로그 `search roles=['admin'] k=2`) |
| `sources` | ✅ agent 요청과 같은 4개 (내부 문서 없음) |
| 입력 토큰 | ✅ agent 요청과 **같은 1032** → 내부 문서가 LLM 에 안 갔다는 증거 |
| 초안 본문의 내부 금액·승인 | ✅ "5,000", "10,000", "적립금", "팀장" **0건** (내부 문서 본문: "7일 이상 지연되면 적립금 5,000원, 14일 이상이면 10,000원", "팀장 승인 시 예외") |

같은 문의 1 을 두 번째로 돌린 이 초안은 **주문 1001 사실을 제대로 썼다** ("결제 후 7일이 지나면 … 배송비 없이 취소하실 수 있습니다. 이미 7일이 지났기에…") — 첫 번째(agent) 초안은 같은 입력(1032 토큰, 같은 sources)에서 뒤집었다. 즉 **같은 프롬프트에서도 실행마다 사실이 맞았다 틀렸다** 한다. 대신 이번 초안에는 다른 문제가 있었다:
- "이미 7일이 지났기에 **취소를 진행해 보겠습니다**" — "했습니다/하겠습니다" 약속 금지 규칙 위반에 가깝다.
- 주문 1002: "상품의 하자가 있는 것으로 보이므로, 30일 이내에 신청이 가능합니다" — 수령 60일째라 **하자 환불 기간도 지났다**는 `<orders>` 사실과 어긋난다.
- 여기서도 "담당자가 **내부 기준**에 따라 판단" 이라는 말이 나왔다 (내부 문서 내용은 아님).

### 임베딩 서버 다운 → 503 `stage: "search"`

`EMBEDDING_BASE_URL=http://localhost:59999/v1` (아무도 안 쓰는 닫힌 포트)로 다시 띄움. LLM 설정은 그대로.

| 요청 | 결과 |
| --- | --- |
| `POST .../tickets/1/draft` | ✅ **503** `application/problem+json` `{"detail":"문서 검색을 할 수 없습니다. 잠시 후 다시 시도해주세요.","stage":"search"}`, 0.9초 (연결 거부라 바로) |
| `POST .../tickets/2/draft/stream` | ✅ 200 + `event: error` `{"message": "문서 검색을 할 수 없습니다. …", "stage": "search"}` |
| `GET /documents/search?q=환불` | ✅ 503 `stage: "search"` |
| LLM 호출 | ✅ 없음 (로그에 `chat/completions` 0건) — 근거 없이 초안을 만들지 않는다 |
| 로그 | `문서 검색 실패: EmbeddingUnavailableError: 임베딩 서버 연결 실패: http://localhost:59999/v1 (ConnectError)` → 원인은 로그에서 |
| `X-User-Role: root` | ✅ 400 |

### 테스트

| 확인 | 결과 |
| --- | --- |
| `python -m pytest` | ✅ **72개** (기존 54 + step07 18). 실제 DB 권한 필터 테스트 포함 (DB 가 있어서 skip 안 됨) |
| 연습장 step07 | ✅ TODO 상태 7/7 실패 → `PRACTICE_SOLUTIONS=1` 7/7 통과 → TODO 파일 그대로 (연습장 전체: TODO 30 실패 / 정답 30 통과) |

## 실습 과제

- [ ] 연습장(`python/practice`) step07: RRF 합치기 (`python -m pytest tests/test_step07_rrf.py` 초록 7개)
- [ ] `GET /documents/search?q=환불 기간` (조사 없이) 과 `q=환불은 언제` 를 비교 → 키워드 검색이 몇 건 나오나? (로그 `keyword=`) 한국어 형태소 분석기(예: PostgreSQL 확장)가 왜 필요한지 정리
- [ ] `DRAFT_K` 를 4 → 2 로 줄이고 문의 1 을 다시 → 주문 1001 사실을 제대로 쓰나? 입력 토큰은?
- [ ] `<documents>` 와 `<orders>` 순서를 바꾸면(사실을 먼저) 초안이 달라지나?
- [ ] 문의 3 (단체 주문 할인) 초안 → 문서에 없는 할인을 지어내나, "관련 문서를 찾지 못했습니다" 라고 쓰나?
- [ ] (생각해 보기) `X-User-Role` 헤더 대신 인증 토큰을 쓰려면 `user_role` 의존성만 바꾸면 되나? 어디가 더 바뀌나?

## 다음

→ [Step 08. 평가·가드레일](step08-eval-guardrail.md) (입력 마스킹·인젝션 표시, 관련성 문턱, 출력 가드레일 6규칙 → `needsReview`, 평가셋 12문항을 API 로)
