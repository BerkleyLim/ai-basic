# 02. Tool Calling / MCP

> 목표: LLM 이 **내 서버의 함수**를 호출하게 만들고, 그 함수를 MCP 로 표준화한다.
> 선행: [01-llm-api](../01-llm-api/README.md), [개념 11~12](../00-concepts/README.md#11-tool-calling-function-calling)
> 상태: 📝 계획 · **우선순위 높음** (2주차, 직접 만들고 실제로 연결하는 게 목표)

## 핵심 개념

### Tool Calling 흐름

```mermaid
sequenceDiagram
    participant U as 사용자
    participant S as 내 서버
    participant L as LLM
    U->>S: "주문 1234 어디쯤 왔어?"
    S->>L: 질문 + 툴 목록(get_order_status ...)
    L-->>S: tool_use: get_order_status(order_id=1234)
    Note over S: 서버가 직접 DB 조회 (LLM 은 실행 권한 없음)
    S->>L: tool_result: {"status": "배송중"}
    L-->>S: "주문 1234는 배송중입니다." (stop_reason=end_turn)
    S-->>U: 답변
```

- LLM 은 "이 함수를 이 인자로 불러줘" 라고 **요청만** 한다. 실행은 내 코드가 한다.
- `stop_reason == "tool_use"` 이면 → 툴 실행 → 결과를 다시 보냄 → `end_turn` 이 나올 때까지 반복 (= **에이전트 루프**의 기본형)

### 툴 정의 = API 스펙

```python
{
    "name": "get_order_status",
    "description": "주문 ID로 배송 상태를 조회한다. 사용자가 주문/배송을 물을 때 사용.",
    "input_schema": {
        "type": "object",
        "properties": {"order_id": {"type": "integer"}},
        "required": ["order_id"],
    },
}
```

- `description` 이 제일 중요하다. LLM 은 이 설명만 보고 **언제** 이 툴을 쓸지 판단한다.

### MCP 는 왜?

| Tool Calling 만 | MCP |
| --- | --- |
| 툴을 내 앱 코드 안에 정의 | 툴을 **별도 MCP 서버**로 분리 |
| 내 앱에서만 사용 | Claude Desktop, Claude Code 등 **여러 AI 클라이언트에서 재사용** |
| 연동 방식이 앱마다 제각각 | 표준 프로토콜 (툴 목록 조회, 호출, 결과) |

## 실습 시나리오 (노트 인용)

실습은 고객지원 노트의 시나리오로 한다.

> "문의 조회 / 문서 검색"을 툴로 → 에이전트
> — [노트: 학습 순서와 연결](../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)

상담원이 "이 고객 주문 어떻게 됐지?" 를 물으면 LLM 이 **문의 조회 / 주문 조회 툴**을 골라 부르는 구조다.
여기서 익힌 것을 Spring 프로젝트 [step04 (주문 조회 툴)](../spring-support-assistant/README.md), step05 (MCP 서버) 에 그대로 붙인다.

## 실습 계획

| 파일 | 내용 |
| --- | --- |
| `01_tool_loop.py` | 툴 1개 `get_order_status` (가짜 주문 데이터) + tool_use 루프를 **직접** 구현 |
| `02_multi_tools.py` | `get_ticket`, `get_order_status`, `get_customer_orders` 여러 개, 병렬 호출, 없는 주문(`is_error`) 처리 |
| `03_tool_runner.py` | SDK 의 Tool Runner 로 루프 자동화 (직접 짠 것과 비교) |
| `mcp_server/` | Python MCP 서버: **문의 조회 / 주문 조회 툴** |
| `README` 연결 가이드 | 만든 MCP 서버를 **Claude Code (`.mcp.json`) 와 Codex (`.codex/config.toml`) 에 실제로 연결** → "3번 문의 요약해줘" 로 확인 |

## 체크리스트

- [ ] tool_use → tool_result 루프를 직접 구현하고 흐름을 설명할 수 있다
- [ ] 툴 description 을 바꾸면 LLM 의 툴 선택이 달라지는 것을 확인
- [ ] MCP 서버를 만들어 AI 클라이언트에서 툴이 호출되는 것을 확인
- [ ] 기존 Java/Node 서버 API 를 MCP 툴로 감싸는 방법 이해 ([연동 가이드](../docs/integration-java-node.md))

## 다음 단계

→ [03. 임베딩 / 벡터 DB](../03-embedding-vectordb/README.md)
