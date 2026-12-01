# 11. Tool Calling (Function Calling)

> [← 개념 목록](README.md) · [← RAG](10-rag.md) · [MCP →](12-mcp.md)

> ✅ 직접 해 봄 (2026-12-01, Ollama qwen2.5:7b) → [02 단계](../02-tool-calling-mcp/README.md)

LLM 이 **"이 함수를 이런 인자로 호출해줘"** 라고 요청하고, 실제 실행은 **우리 서버가** 하는 구조.

```
사용자: "주문 1234 배송 상태 알려줘"
LLM:    → tool_use: get_order_status(order_id=1234)   ← LLM 은 요청만 함
서버:   → DB 조회 실행 → 결과 {"status": "배송중"}을 LLM 에 다시 전달
LLM:    → "주문 1234는 현재 배송중입니다."
```

- LLM 은 DB 에 직접 접근하지 않는다. **우리 코드가 실행 권한을 쥐고 있다** → 보안/권한 제어 가능.

> 비유: LLM 이 **Controller 를 호출하는 클라이언트**가 되고, 툴 = API 엔드포인트.

- ✅ 실측: "김민수 고객 주문 배송 상태" → 모델이 `get_customer_orders("김민수")` 를 골라 호출 → 정확히 답함.
- ⚠️ 7B 모델은 **두 단계 이상**(문의 조회 → 그 고객의 주문 조회) 을 잘 못 이었다 → 툴을 업무 단위로 묶거나 더 큰 모델.

---

[← 개념 목록](README.md) · [← RAG](10-rag.md) · [MCP →](12-mcp.md)
