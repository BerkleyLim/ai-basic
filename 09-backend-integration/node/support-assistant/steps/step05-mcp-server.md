# Step 05 (Node). 이 앱의 조회 기능을 MCP 서버로 노출

> 목표: 기존 백엔드(Express)가 **자기 기능을 MCP 툴로 내놓는다**. Claude Code · Codex · 다른 앱의 LLM 이 `POST /mcp` 로 붙어서 문의·주문을 조회한다.
> 선행: [step04](step04-order-facts.md), Python [02 Tool Calling / MCP](../../../../02-tool-calling-mcp/README.md), [개념 12 MCP](../../../../00-concepts/12-mcp.md)
> 같은 내용 Spring 판: [step05](../../../spring/support-assistant/steps/step05-mcp-server.md) (왜 기존 백엔드가 툴을 내놓는지, 조회만 노출, 보안 주의) — **설명은 그쪽, 여기는 Node 에서 달라지는 점 위주**

> 📌 노트 인용 — [이 저장소에서의 학습 순서와 연결](../../../../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)
>
> "문의 조회 / 문서 검색"을 툴로 → 에이전트
>
> → 02 에서는 Python 으로 **별도 MCP 서버**를 만들었다. 실무에서 더 흔한 건 **이미 있는 백엔드가 자기 API 를 툴로도 내놓는** 것이다. 비즈니스 로직을 그대로 쓴다.

**MCP (Model Context Protocol)** = LLM 앱이 외부 기능(툴)을 찾고(`tools/list`) 부르는(`tools/call`) 표준 규약. JSON-RPC 메시지를 HTTP 로 주고받는다. JDBC 가 "DB 마다 같은 API" 이듯 MCP 는 "툴 제공자마다 같은 API".

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph CLIENTS["MCP 클라이언트 (LLM 을 가진 쪽)"]
        CC["Claude Code"]
        PY["Python 앱 + 자체 LLM<br/>(02 의 방식, URL 만 바꿈)"]
    end
    subgraph APP["Node 앱 :8091 (Express 하나)"]
        MCP["POST /mcp<br/>mcpRouter (Streamable HTTP, stateless)"]
        T["createSupportMcpServer<br/>registerTool × 4 (조회 전용)"]
        TS["TicketService"]
        OS["OrderService"]
        REST["기존 REST API<br/>/tickets, /assistant/..."]
        MCP --> T --> TS
        T --> OS
        REST --> TS
    end
    CC --> MCP
    PY --> MCP

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class MCP,T done
```

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class mcpRouter_ts {
        <<express.Router /mcp>>
        localhostHostValidation()
        POST / : 요청마다 McpServer + Transport
        GET, DELETE / : 405
    }
    class supportMcpServer_ts {
        +createSupportMcpServer(ticketService, orderService) McpServer
        get_ticket(ticketId)
        list_open_tickets()
        get_customer_orders(customerName)
        get_order_status(orderId)
    }
    class TicketService
    class OrderService {
        +findByCustomer(name)
        +findById(orderId)
    }
    mcpRouter_ts --> supportMcpServer_ts
    supportMcpServer_ts --> TicketService : 기존 서비스 그대로
    supportMcpServer_ts --> OrderService
```

## 흐름

```
Python MCP 클라이언트: Client("http://localhost:8091/mcp")
  → POST /mcp  initialize                    ← serverInfo {name: support-node}, instructions
  → POST /mcp  tools/list                    ← 툴 4개 (입력 스키마 = zod → JSON Schema)
  → POST /mcp  tools/call get_ticket {"ticketId": 3}
       mcpRouter: new McpServer + new StreamableHTTPServerTransport({ sessionIdGenerator: undefined })
       → ticketService.get(3)                (REST API 와 같은 서비스)
  ← {"content":[{"type":"text","text":"{\"id\":3,\"customerName\":\"박준호\",...}"}]}
  → tools/call get_order_status {"orderId": 9999}
       → findById → null → throw NotFoundError("주문 9999 를 찾을 수 없습니다")
  ← {"content":[{"type":"text","text":"주문 9999 를 찾을 수 없습니다"}], "isError": true}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `package.json` | `@modelcontextprotocol/sdk` **1.32.2** (npm latest, 2026-12-03 확인. Node ≥18, zod `^3.25 \|\| ^4.0` → 이 앱의 zod 4.6.7 하나로 dedupe) | `spring-ai-starter-mcp-server-webmvc:2.1.0` |
| `src/assistant/mcp/supportMcpServer.ts` | `registerTool` 4개 — 기존 `TicketService`·`OrderService` 호출, **조회만**. 이름·설명은 Spring 과 같은 문구 | `SupportMcpTools` (`@McpTool`) |
| `src/assistant/mcp/mcpRouter.ts` | `POST /mcp` Streamable HTTP (stateless), Host 헤더 검사, GET/DELETE 405 | `spring.ai.mcp.server.protocol: STREAMABLE` |
| `src/order/orderService.ts` | `findById` (step04 에서 미리 추가) | `OrderService.findById` |
| `src/app.ts` | `app.use('/mcp', mcpRouter(ticketService, orderService))` | 자동 구성 |
| `test/supportMcpServer.test.ts` | 툴 4개 · 결과 · `isError` · 잘못된 인자 (HTTP 없이 `InMemoryTransport`) | (없음, Node 에서 추가) |

## 핵심 포인트 (Node 에서 달라지는 것)

공통 설명(기존 서비스 재사용, 조회만 노출, 인증 없음 주의)은 [Spring step05 핵심 포인트](../../../spring/support-assistant/steps/step05-mcp-server.md#핵심-포인트)를 본다.

### 1. 어노테이션 스캔 대신 `registerTool` 로 손으로 등록

```ts
server.registerTool(
  'get_ticket',
  {
    description: '고객 문의 1건을 ID 로 조회한다. ...',
    inputSchema: { ticketId: z.number().int().describe('문의 ID') },  // = @McpToolParam
    annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
  },
  async ({ ticketId }) => json(await ticketService.get(ticketId)),     // ticketId 는 number 로 타입 추론
);
```

- 입력 스키마는 **zod** 로 적는다. step00 에서 요청 본문 검증에 쓰던 그 zod — SDK 가 JSON Schema 로 바꿔 `tools/list` 에 싣고, `tools/call` 인자도 검증한다 (`"ticketId": "abc"` → `isError`).
- 결과는 직접 `{ content: [{ type: 'text', text: JSON.stringify(...) }] }` 로 만든다 (Spring AI 는 반환 객체를 알아서 JSON 으로).
- `annotations.readOnlyHint` 로 "조회 전용" 을 클라이언트에 알린다. **힌트일 뿐** 이고, 실제로 안전한 건 쓰기 툴을 아예 안 만들었기 때문이다.
- SDK 버전 확인: `tool()` 은 deprecated, `registerTool()` 을 쓴다 (`node_modules/@modelcontextprotocol/sdk/dist/esm/server/mcp.d.ts` 에서 확인).

### 2. 에러 → `isError` 는 SDK 가 해 준다

툴 함수가 던진 에러는 SDK(`McpServer` 의 `tools/call` 처리기)가 잡아서 `{ isError: true, content: [{ text: err.message }] }` 로 바꾼다 (`dist/esm/server/mcp.js` 의 `createToolError`). 그래서 REST 와 **같은 `NotFoundError`** 를 그대로 던지면 된다 → 메시지 "문의를 찾을 수 없습니다. id=999" 가 Spring 판과 똑같이 클라이언트에 간다. (Python 02 의 FastMCP 는 `ToolError` 로 감싸야 했다.)

### 3. stateless Streamable HTTP — 엔드포인트가 코드에 다 보인다

```ts
router.post('/', async (req, res) => {
  const server = createSupportMcpServer(ticketService, orderService);
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined }); // undefined = 세션 없음
  res.on('close', () => { void transport.close(); void server.close(); });
  await server.connect(transport);
  await transport.handleRequest(req, res, req.body);   // express.json() 이 읽은 본문을 넘긴다
});
```

- **요청마다** 서버를 만들고 닫는다 (SDK 예제 `simpleStatelessStreamableHttp` 방식). 세션을 메모리에 안 두니 서버를 여러 대로 늘려도 REST 처럼 동작한다. 툴 등록은 함수 4번 호출이라 가볍다.
- Spring 은 설정 한 줄(`protocol`)에 따라 엔드포인트가 달라졌고 **기본값이 문서와 달라 404** 가 났다. Node 는 `app.use('/mcp', ...)` 로 직접 붙이니 그 함정이 없다. 그래도 확인은 같은 방법으로: `curl` 로 찔러 본다 (아래 결과).
- 응답은 `Content-Type: text/event-stream` (SSE 한 이벤트). 클라이언트는 `Accept: application/json, text/event-stream` 를 보내야 하고, 빠지면 **406**.

### 4. Host 헤더 검사 (DNS rebinding 방어)

`/mcp` 는 인증이 없다. 악성 웹페이지가 DNS 를 바꿔 브라우저가 `localhost:8091` 을 부르게 하는 공격(DNS rebinding)을 막으려고 SDK 의 `localhostHostValidation()` 을 붙였다 → Host 가 `localhost` / `127.0.0.1` / `[::1]` 이 아니면 **403**. SDK 의 `createMcpExpressApp()` 기본값과 같다. 다른 서버에서 붙여야 하면 `hostHeaderValidation([...허용 목록])` + 토큰 인증 (실습 과제).

## 실행 & 확인

```bash
cd 09-backend-integration/node/support-assistant && npm run dev

# Python MCP 클라이언트 (02 와 같은 클라이언트, URL 만 8091)
~/miniconda3/envs/ai-basic/bin/python -c "import asyncio; from mcp import Client
async def m():
    async with Client('http://localhost:8091/mcp') as c:
        print([t.name for t in (await c.list_tools()).tools])
        r = await c.call_tool('get_order_status', {'orderId': 9999}); print(r.is_error, r.content[0].text)
asyncio.run(m())"

# 엔드포인트 직접 확인
curl -i localhost:8091/mcp                                                   # 405
curl -s -X POST localhost:8091/mcp -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"0"}}}'

# Claude Code 에 붙이기: .mcp.json 에 {"type": "http", "url": "http://localhost:8091/mcp"}
npx vitest run test/supportMcpServer.test.ts
```

## 실제로 돌려본 결과 (2026-12-03)

| 확인 | 결과 |
| --- | --- |
| `npx vitest run test/supportMcpServer.test.ts` (InMemoryTransport) | ✅ 4개 통과 |
| Python MCP 클라이언트 (`mcp` 2.x `Client`, conda `ai-basic`) `tools/list` | ✅ 툴 4개. 스키마 자동 생성: `ticketId` / `orderId` = `integer` (+ `minimum/maximum` ±2^53-1 = JS 안전 정수 범위), `customerName` = `string`, `required` 포함, 설명은 `.describe()` 문구 |
| `get_ticket(3)` | ✅ `{"id":3,"customerName":"박준호","title":"단체 주문",...}` |
| `list_open_tickets` | ✅ `[{"id":1,...},{"id":2,...},{"id":3,...}]` (id·이름·제목만) |
| `get_customer_orders("김민수")` | ✅ 1001, 1002 (주문일 내림차순), 날짜는 `"2026-11-21"` 형태 (step04 의 DATE 파서) |
| `get_order_status(1001)` | ✅ `{"orderId":1001,...,"status":"DELAYED","carrierNote":"물류센터 출고 지연"}` |
| `get_ticket(999)` / `get_order_status(9999)` | ✅ `is_error=True` + "문의를 찾을 수 없습니다. id=999" / "주문 9999 를 찾을 수 없습니다" (Spring 판과 같은 문구) |
| 서버 로그 | `mcp tool=get_ticket ticketId=3` … 툴 호출마다 한 줄 |
| `curl` 엔드포인트 확인 | `GET /mcp` **405** · `Accept` 없는 POST **406** · `Host: evil.example.com` **403** · `initialize` **200** `text/event-stream`, `serverInfo {"name":"support-node","version":"0.5.0"}`, `instructions` 전달 |
| 처음부터 `POST /mcp` 로 붙었나 | ✅ Spring 처럼 404 가 나지 않았다 (라우터에 직접 붙여서) |
| Claude Code 연결 | ⏸ 이번에는 확인 안 함 (Spring 판에서 같은 `.mcp.json` 방식으로 확인됨) |

## 실습 과제

- [ ] 툴 하나 추가: `get_ticket_with_orders(ticketId)` — 문의 + 그 고객 주문 + `orderFacts` (02 practice ex02 의 Node 판)
- [ ] description 을 "조회" 한 단어로 바꾸고 Claude Code 가 툴을 제대로 고르는지 비교 (02 ex04)
- [ ] `/mcp` 에 `Authorization: Bearer <토큰>` 검사 미들웨어 붙이기 (토큰은 환경 변수, `.env` 커밋 금지)
- [ ] `sessionIdGenerator: () => randomUUID()` 로 바꿔 stateful 로 돌려 보고, 응답 헤더 `mcp-session-id` 와 서버 재시작 시 무슨 일이 생기는지 확인

## 다음

→ [Step 06. FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)](step06-document-ingest.md)
