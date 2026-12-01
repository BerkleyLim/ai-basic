# 08. 통합 — 고객지원 AI 서비스 한 벌 (Python)

> 목표: 01~07 에서 **따로** 익힌 것을 **하나의 서비스**로 합친다. 그다음 같은 구조를 Java(Spring)와 Node.js(TypeScript)로 옮긴다.
> 선행: 01 ~ 07 (각 단계는 독립이라 순서대로 다 안 해도 되지만, 08 은 전부 쓴다)
> 상태: 📝 계획

## 왜 따로 하나 더 만드나

- 01~07 은 **주제별 독립 학습**이다. 각 폴더만 열어도 돌아가게, 같은 고객지원 시나리오·데이터만 공유한다.
- 그런데 실무는 이것들이 **한 요청 안에서 같이** 돈다. 붙일 때 생기는 문제(타임아웃 겹침, 에러 전파, 지표, 권한)는 따로 할 때 안 보인다.
- 그래서 Python 으로 한 번 **통합해 보고** → 그 구조를 Spring / Node 로 옮긴다. (설계를 언어와 분리해서 익히기)

```mermaid
flowchart LR
    subgraph PY["Python (원리)"]
        S1["01~07<br/>주제별 독립"] --> S8["08 통합<br/>서비스 한 벌"]
    end
    subgraph PROD["실무 언어로 옮기기"]
        J["Java<br/>spring-support-assistant"]
        N["Node.js + TypeScript<br/>node-support-assistant (예정)"]
    end
    S8 --> J
    S8 --> N
    J --> FE["프론트 (상담원 화면)"]
    N --> FE
```

## 만들 것: "답변 초안 만들기" 한 요청 안에서 일어나는 일

```mermaid
sequenceDiagram
    participant FE as 상담원 화면
    participant API as 08 서비스 (FastAPI)
    participant G as 가드레일 (06)
    participant RAG as 검색 (03·04, pgvector)
    participant MCP as MCP 서버 (02)
    participant LLM as 자체 LLM (01, Ollama/vLLM)
    participant M as 지표·로그 (07)

    FE->>API: POST /tickets/1/draft
    API->>G: 입력 검사 (<ticket> 태그, 인젝션, 개인정보)
    API->>RAG: 문의 내용으로 FAQ 검색 (권한 필터는 SQL 에서)
    RAG-->>API: FAQ 3건 + 출처
    API->>LLM: system + FAQ + 문의 + MCP 툴 목록
    LLM-->>API: tool_calls: get_ticket_with_orders(1)
    API->>MCP: tools/call
    MCP-->>API: 문의 + 주문 (배송지연)
    API->>LLM: 툴 결과
    LLM-->>API: 초안 (스트리밍)
    API->>G: 출력 검사 (비밀번호 요구 금지 등)
    API-->>FE: 초안 + 출처 (SSE)
    API->>M: TTFT, 토큰, 툴 호출 수, 검색 시간, 에러
```

| 단계 | 이 서비스에서 맡는 부분 | 원본 |
| --- | --- | --- |
| 01 LLM API | `LlmClient` 하나로 Ollama ↔ vLLM ↔ Claude 교체, 스트리밍 | [01](../01-llm-api/README.md) |
| 02 Tool Calling / MCP | 문의·주문 조회를 MCP 서버로, 우리 앱이 MCP 호스트 | [02](../02-tool-calling-mcp/README.md) |
| 03 임베딩 / 벡터DB | FAQ 를 bge-m3 로 임베딩, pgvector 저장 | [03](../03-embedding-vectordb/README.md) |
| 04 RAG | 검색 → 프롬프트 조립 → **출처는 백엔드가** 붙임 | [04](../04-rag/README.md) |
| 05 Agent | 툴 호출 반복 상한, 사람 승인(초안까지만) | [05](../05-agent/README.md) |
| 06 평가 / 가드레일 | 입력·출력 검사, 평가셋으로 회귀 테스트 | [06](../06-eval-guardrail/README.md) |
| 07 LLMOps | 지표(Prometheus), 로그, 장애 재현, 모델 교체 | [07](../07-llmops/README.md) |

## 완료 기준

- [ ] `docker compose up` 한 번으로 서비스 + DB + MCP 서버가 뜬다 (LLM 은 Ollama)
- [ ] 초안 요청 하나에 검색·툴·LLM·가드레일이 모두 동작하고 출처가 붙는다
- [ ] 평가셋 10건이 통과한다 (비밀번호 요구 금지 포함)
- [ ] Ollama / MCP 서버 / DB 를 하나씩 내렸을 때 사용자 응답과 로그가 의도대로다 (503, 부분 응답 등)
- [ ] 이 구조를 그림 한 장 + 표 하나로 설명할 수 있다 → Spring / Node 로 옮길 설계서

## 다음

→ Java: [spring-support-assistant](../spring-support-assistant/README.md) · Node.js(TypeScript): `node-support-assistant/` (예정) · [연동 가이드](../docs/integration-java-node.md)
