# 12. MCP (Model Context Protocol)

> [← 개념 목록](README.md) · [← Tool Calling](11-tool-calling.md) · [Agent →](13-agent.md)

> ✅ 직접 만들고 연결해 봄 (2026-12-01) → [02 단계](../02-tool-calling-mcp/README.md)

Tool Calling 의 툴을 **표준 프로토콜로 포장**해서 **앱 밖의 별도 서버**로 뺀 것.

```mermaid
flowchart LR
    subgraph C["MCP 클라이언트 (LLM 을 가진 쪽)"]
        A1["우리 앱 + Ollama"]
        A2["Claude Code"]
        A3["Codex"]
    end
    S["MCP 서버<br/>support<br/>(문의·주문 조회 툴 4개)"]
    A1 --> S
    A2 --> S
    A3 --> S
    S --> DB[("업무 데이터")]
```

- 툴을 MCP 서버로 한 번 만들어두면, Claude Code / Codex / 우리 앱 어디서든 연결해서 쓸 수 있다.
- 툴 정의(이름, 설명, 입력 스키마)와 호출 방식(`tools/list`, `tools/call`)이 표준화되어 있다.
- 폐쇄망에서는 Claude Code 를 못 쓰므로 **우리 앱이 MCP 클라이언트**가 되고 사내 LLM 이 툴을 고른다.

> 비유: 각 앱마다 따로 만들던 연동을 **USB 규격**처럼 통일한 것. 또는 툴 버전의 **OpenAPI 스펙 + 표준 서버**.

---

[← 개념 목록](README.md) · [← Tool Calling](11-tool-calling.md) · [Agent →](13-agent.md)
