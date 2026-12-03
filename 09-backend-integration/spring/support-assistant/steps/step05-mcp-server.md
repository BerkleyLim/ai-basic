# Step 05. 이 앱의 조회 기능을 MCP 서버로 노출

> 목표: 기존 백엔드(Spring)가 **자기 기능을 MCP 툴로 내놓는다**. Claude Code · Codex · 다른 앱의 LLM 이 `POST /mcp` 로 붙어서 문의·주문을 조회한다.
> 선행: [step04](step04-order-facts.md), Python [02 Tool Calling / MCP](../../../../02-tool-calling-mcp/README.md) (MCP 개념, 별도 MCP 서버), [개념 12 MCP](../../../../00-concepts/12-mcp.md)

> 📌 노트 인용 — [이 저장소에서의 학습 순서와 연결](../../../../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)
>
> "문의 조회 / 문서 검색"을 툴로 → 에이전트
>
> → 02 에서는 Python 으로 **별도 MCP 서버**를 만들었다. 실무에서 더 흔한 건 **이미 있는 백엔드가 자기 API 를 툴로도 내놓는** 것이다. 비즈니스 로직·권한·트랜잭션을 그대로 쓴다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph CLIENTS["MCP 클라이언트 (LLM 을 가진 쪽)"]
        CC["Claude Code"]
        CX["Codex"]
        PY["Python 앱 + 자체 LLM<br/>(02 의 03_mcp_local_llm.py 방식)"]
    end
    subgraph APP["Spring 앱 :8090"]
        MCP["POST /mcp<br/>(Spring AI MCP Server, Streamable HTTP)"]
        T["SupportMcpTools<br/>@McpTool × 4 (조회 전용)"]
        TS["TicketService"]
        OS["OrderService"]
        REST["기존 REST API<br/>/tickets, /assistant/..."]
        MCP --> T --> TS
        T --> OS
        REST --> TS
    end
    CC --> MCP
    CX --> MCP
    PY --> MCP

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class MCP,T done
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class SupportMcpTools {
        <<@Component>>
        +getTicket(ticketId) "get_ticket"
        +listOpenTickets() "list_open_tickets"
        +getCustomerOrders(customerName) "get_customer_orders"
        +getOrderStatus(orderId) "get_order_status"
    }
    class TicketService
    class OrderService {
        +findByCustomer(name)
        +findById(orderId)
    }
    SupportMcpTools --> TicketService : 기존 서비스 그대로
    SupportMcpTools --> OrderService
```

## 흐름

```
Claude Code: "3번 문의 내용 알려줘"
  → POST /mcp  tools/list                → 툴 4개 (이름·설명·입력 스키마는 메서드 시그니처에서 자동 생성)
  → POST /mcp  tools/call get_ticket {"ticketId": 3}
  → SupportMcpTools.getTicket(3) → TicketService.get(3)   (REST API 와 같은 서비스)
  ← {"id":3, "customerName":"박준호", "title":"단체 주문", ...}
```

## 추가 / 변경한 파일

| 파일 | 역할 |
| --- | --- |
| `build.gradle` | `org.springframework.ai:spring-ai-starter-mcp-server-webmvc:2.1.0` (Spring Boot 4.2.0 · Spring 7.1.0 기준 빌드 — Maven Central pom 으로 확인) |
| `assistant/mcp/SupportMcpTools.java` | `@McpTool` 4개 — 기존 `TicketService` · `OrderService` 호출, **조회만** |
| `order/OrderService.java` | `findById` 추가 (get_order_status) |
| `application.yml` | `spring.ai.mcp.server.name / instructions` |

## 핵심 포인트

### 1. 어노테이션만 붙이면 툴이 된다 — 이름·설명·스키마

```java
@McpTool(name = "get_ticket", description = "고객 문의 1건을 ID 로 조회한다. ...")
public TicketDto.Response getTicket(@McpToolParam(description = "문의 ID", required = true) Long ticketId)
```

- 입력 스키마(JSON Schema)는 **메서드 파라미터 타입**에서, 결과는 반환 타입을 JSON 으로. Python 의 `@server.tool()` + 타입 힌트와 같은 방식.
- 기본 설정: Streamable HTTP, 엔드포인트 `/mcp`, 어노테이션 자동 스캔 (`spring-configuration-metadata.json` 으로 확인).

### 2. 기존 서비스를 그대로 쓴다

툴 메서드는 얇은 어댑터다. 조회 로직·트랜잭션(readOnly)·예외(`NotFoundException`)를 REST Controller 와 **공유**한다. MCP 서버를 따로 만들면 이 로직이 두 벌이 된다.

### 3. 조회만 노출한다

답변 등록·환불 같은 **쓰기 툴은 만들지 않는다**. LLM 이 잘못 골라도 데이터가 바뀌지 않게 (05 Agent: 작은 모델은 엉뚱한 툴·인자를 고른다). 쓰기가 필요하면 05 처럼 업무 규칙(코드) → 사람 승인을 거친다.

### 4. 보안 주의

- 지금 `/mcp` 는 **인증이 없다**. 로컬 실습 전용. 운영에서는 Spring Security 로 토큰 인증 + 사내망만.
- 툴 결과는 LLM 입력이 된다 → 개인정보는 06 처럼 마스킹 검토.

## 실행 & 확인

```bash
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun
# MCP 클라이언트로 (02 의 Python 클라이언트, URL 만 바꿈)
python -c "import asyncio; from mcp import Client
async def m():
    async with Client('http://localhost:8090/mcp') as c: print([t.name for t in (await c.list_tools()).tools])
asyncio.run(m())"
# Claude Code 에 붙이기: .mcp.json 에 {"type": "http", "url": "http://localhost:8090/mcp"}
```

## 실제로 돌려본 결과 (2026-12-03)

| 확인 | 결과 |
| --- | --- |
| 기동 로그 | `McpServerAutoConfiguration : Registered tools: 4` |
| Python MCP 클라이언트 `tools/list` | 툴 4개. 입력 스키마 자동 생성 (`ticketId` integer/int64, `customerName` string, 설명은 `@McpToolParam`) |
| `get_ticket(3)`, `list_open_tickets`, `get_customer_orders("김민수")`, `get_order_status(1001)` | ✅ 정상 (기존 Service 결과 그대로) |
| `get_ticket(999)`, `get_order_status(9999)` | ✅ `is_error=True` + "문의를 찾을 수 없습니다. id=999" / "주문 9999 를 찾을 수 없습니다" — 예외 메시지가 그대로 전달됨 (02 Python SDK 는 `ToolError` 로 감싸야 했다) |
| **Claude Code** (`.mcp.json` 에 `"type": "http", "url": "http://localhost:8090/mcp"`) | ✅ "무선 이어폰, 배송 지연(DELAYED)" |

### 막혔던 것: 기본 통신 방식이 문서와 달랐다

- 설정 메타데이터(`spring-configuration-metadata.json`)에는 `spring.ai.mcp.server.protocol` 기본값이 `streamable` 로 적혀 있었다.
- 그런데 실제로는 **예전 SSE 방식**으로 떴다: `GET /sse` 는 연결이 계속 열려 있고 `POST /mcp/message` 는 400, `POST /mcp` 는 **404**.
- Python MCP 2.x 클라이언트는 Streamable HTTP 만 써서 `initialize` 에서 `Not Found`.
- 해결: `application.yml` 에 `protocol: STREAMABLE` **명시**. → 문서의 기본값을 믿지 말고, **떠 있는 엔드포인트를 직접 찔러 본다** (`curl -X POST /mcp`).

## 실습 과제

- [ ] 툴 하나 추가: `get_ticket_with_orders(ticketId)` — 문의 + 그 고객 주문 + `OrderFacts` (02 practice ex02 의 Spring 판)
- [ ] description 을 "조회" 한 단어로 바꾸고 Claude Code 가 툴을 제대로 고르는지 비교 (02 ex04)
- [ ] `/mcp` 에 Spring Security 토큰 인증 붙이기

## 다음

→ [Step 06. FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)](step06-document-ingest.md)
