# Step 05 (Python). 이 앱의 조회 기능을 MCP 서버로 노출

> 목표: 기존 백엔드(FastAPI)가 **자기 기능을 MCP 툴로 내놓는다**. Claude Code · Codex · 다른 앱의 LLM 이 **같은 앱, 같은 포트(8092)의 `POST /mcp`** 로 붙어서 문의·주문을 조회한다. 툴 이름·설명·인자 이름은 [Spring step05](../../../spring/support-assistant/steps/step05-mcp-server.md) 와 같다.
> Python 판에서 달라지는 점: Spring AI 의 `@McpTool` 자동 스캔 대신 공식 `mcp` SDK 의 `MCPServer` + `@mcp_server.tool()`, 그리고 **FastAPI 앱에 MCP 라우트와 세션 관리자를 직접 붙이는** 두 줄.
> 선행: [step04](step04-order-facts.md), [02 Tool Calling / MCP](../../../../02-tool-calling-mcp/README.md) (같은 SDK 로 만든 **별도** MCP 서버), [개념 12 MCP](../../../../00-concepts/12-mcp.md)

> 📌 노트 인용 — [이 저장소에서의 학습 순서와 연결](../../../../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)
>
> "문의 조회 / 문서 검색"을 툴로 → 에이전트
>
> → 02 에서는 **별도 MCP 서버**(`02-tool-calling-mcp/mcp_server/server.py`, 메모리 샘플 데이터)를 만들었다. 실무에서 더 흔한 건 **이미 있는 백엔드가 자기 API 를 툴로도 내놓는** 것이다. 같은 SDK 지만 이번에는 기존 서비스·DB 를 그대로 쓴다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph CLIENTS["MCP 클라이언트 (LLM 을 가진 쪽)"]
        CC["Claude Code"]
        CX["Codex"]
        PY["Python 앱 + 자체 LLM<br/>(02 의 03_mcp_local_llm.py 방식)"]
    end
    subgraph APP["FastAPI 앱 :8092 (uvicorn 프로세스 하나)"]
        MCP["POST /mcp<br/>(mcp SDK, Streamable HTTP)"]
        T["app/assistant/mcp/tools.py<br/>@mcp_server.tool × 4 (조회 전용)"]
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

### 구조

```mermaid
classDiagram
    direction LR
    class tools {
        <<module app/assistant/mcp/tools.py>>
        mcp_server : MCPServer
        get_ticket(ticketId)
        list_open_tickets()
        get_customer_orders(customerName)
        get_order_status(orderId)
    }
    class main {
        <<module app/main.py>>
        lifespan : session_manager.run()
        app.router.routes += Route("/mcp")
    }
    class TicketService
    class OrderService {
        +find_by_customer(name)
        +find_by_id(order_id)
    }
    main --> tools
    tools --> TicketService : 기존 서비스 그대로
    tools --> OrderService
```

## 흐름

```
Claude Code: "3번 문의 내용 알려줘"
  → POST /mcp  initialize                → mcp-session-id 헤더 발급 (세션 관리자)
  → POST /mcp  tools/list                → 툴 4개 (입력 스키마는 함수 파라미터 타입 + Field(description) 에서 자동 생성)
  → POST /mcp  tools/call get_ticket {"ticketId": 3}
  → (스레드 풀) get_ticket(3) → TicketService.get(3)   (REST API 와 같은 서비스, 연결 짧게)
  ← {"id":3, "customerName":"박준호", "title":"단체 주문", ...}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/assistant/mcp/tools.py` | `MCPServer` + 툴 4개 — 기존 `TicketService` · `OrderService` 호출, **조회만**. 없으면 `ToolError` | `SupportMcpTools` (`@McpTool`) |
| `app/main.py` | MCP 라우트를 FastAPI 라우터에 추가 + lifespan 에서 세션 관리자 시작 | `spring-ai-starter-mcp-server-webmvc` 자동 설정 + `application.yml` |
| `app/order/service.py` | `find_by_id` (get_order_status) | `OrderService.findById` |
| `tests/test_mcp_tools.py` | in-memory MCP 클라이언트로 툴 계약 검증 3개 (DB 없이, 서비스는 monkeypatch) | (Spring 에는 없음) |

패키지 추가 없음 (`mcp` 2.3.0 은 02 단계에서 이미 설치).

## 핵심 포인트

### 1. 데코레이터 + 타입 힌트 = 툴 정의

```python
@mcp_server.tool(name="get_ticket",
                 description="고객 문의 1건을 ID 로 조회한다. 문의 제목, 내용, 고객 이름, 처리 상태를 돌려준다.")
def get_ticket(ticketId: Annotated[int, Field(description="문의 ID")]) -> TicketResponse:
```

- 입력 스키마는 **파라미터 타입**(Pydantic)에서, 결과는 반환 타입(Pydantic 모델 → `structuredContent` + JSON 텍스트). `@McpTool` + `@McpToolParam` 과 같은 일.
- 인자 이름을 일부러 **camelCase**(`ticketId`) 로 썼다. 입력 스키마의 속성 이름 = 파라미터 이름이라, snake_case 로 쓰면 Spring 판(`ticketId`)과 툴 계약이 달라진다. 클라이언트가 어느 언어 서버에 붙어도 같은 툴을 보게 하려고.
- `list[...]` 를 돌려주면 구조화 결과는 `{"result": [...]}` 로 감싸지고, 텍스트 결과는 **항목마다 TextContent 하나씩** 나온다 (`list_open_tickets` 실측: content 3개).

### 2. FastAPI 앱 안에 붙이기 — 라우트만 옮기고, 세션 관리자는 직접 켠다

SDK 의 `mcp_server.streamable_http_app()` 은 **독립 Starlette 앱**(라우트 `/mcp` 하나 + lifespan 에서 세션 관리자 시작)을 만든다. 같은 포트에 붙이는 방법을 설치된 SDK 코드(`mcp/server/lowlevel/server.py`, `streamable_http_manager.py`)를 읽고 실험해서 골랐다:

```python
_mcp_app = mcp_server.streamable_http_app(streamable_http_path="/mcp")
app.router.routes.extend(_mcp_app.routes)          # Route("/mcp") 를 FastAPI 라우터에 그대로

@asynccontextmanager
async def lifespan(_):
    ...                                            # 테이블 생성 (기존)
    async with mcp_server.session_manager.run():   # Starlette 앱의 lifespan 이 하던 일을 우리가
        yield
```

| 시도 | 결과 (실측) |
| --- | --- |
| `app.mount("/mcp", streamable_http_app(streamable_http_path="/"))` | `POST /mcp` → **307** → `/mcp/`. Python SDK 클라이언트는 같은 출처 307 은 따라가지만 요청마다 왕복이 하나 더 늘고, 안 따라가는 클라이언트는 실패 |
| 라우트만 옮기고 `session_manager.run()` 을 안 켬 | `POST /mcp` → **500** `RuntimeError: Task group is not initialized. Make sure to use run().` |
| **라우트 옮기기 + lifespan 에서 `run()`** (채택) | `POST /mcp` 200, `mcp-session-id` 발급 |

Spring 은 스타터가 자동 설정으로 다 해 줬지만 (대신 기본 통신 방식이 문서와 달라서 막혔다), Python 은 **붙이는 코드가 눈에 보이는** 대신 직접 짜야 한다. `session_manager.run()` 은 인스턴스당 **한 번만** 부를 수 있다 → `with TestClient(app)` 를 여러 번 열면 두 번째에 실패하므로, 툴 테스트는 HTTP 없이 `Client(mcp_server)`(in-memory)로 했다.

### 3. 기존 서비스를 그대로 쓴다 — sync 함수여도 된다

툴 함수는 얇은 어댑터다. psycopg 동기 드라이버를 쓰는 `TicketService` 를 그대로 부른다. SDK 가 `def` 툴은 `anyio.to_thread.run_sync` 로 **스레드 풀**에서 돌린다 (`mcp/server/mcpserver/utilities/func_metadata.py`) → 이벤트 루프가 안 막힌다. FastAPI 의 `def` 핸들러와 같은 그림.

### 4. 없는 데이터 = `ToolError` (그냥 예외는 이유가 숨는다)

```python
except NotFoundError as e:
    raise ToolError(str(e)) from e     # → is_error=True, "Error executing tool get_ticket: 문의를 찾을 수 없습니다. id=999"
```

`NotFoundError` 를 그대로 던지면 SDK 가 메시지를 숨기고 `"Error executing tool get_ticket"` 만 보낸다 (이번에 `LookupError("secret 1")` 로 다시 확인: 클라이언트는 `is_error=True`, 텍스트에 "secret" 없음). Spring AI 는 예외 메시지를 그대로 보냈다 → **언어마다 기본값이 다르다**. 내부 정보가 새지 않게 "보여 줘도 되는 이유" 만 `ToolError` 로 감싼다.

### 5. 조회만 노출한다

답변 등록·환불 같은 **쓰기 툴은 만들지 않는다**. LLM 이 잘못 골라도 데이터가 바뀌지 않게 (05 Agent).

### 6. 보안 — 인증 없음, 대신 DNS rebinding 방어는 켜져 있다

- `streamable_http_app()` 의 `host` 기본값이 `127.0.0.1` 이라 SDK 가 **Host 헤더 검사**를 자동으로 켠다: `Host: evil.example` 로 보내면 **421 Invalid Host header** (실측). 브라우저의 악성 페이지가 로컬 MCP 서버를 찌르는 공격 방어.
- 그래도 `/mcp` 에 **인증은 없다**. 로컬 실습 전용. `--host 0.0.0.0` 으로 열 거면 `transport_security` 로 허용 Host 를 정하고 토큰 인증(`MCPServer(auth=..., token_verifier=...)`) + 사내망만.
- 툴 결과는 LLM 입력이 된다 → 개인정보(고객 이름 등)는 마스킹 검토.

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092
# MCP 클라이언트로 (02 의 Python 클라이언트, URL 만 바꿈)
python -c "import asyncio; from mcp import Client
async def m():
    async with Client('http://localhost:8092/mcp') as c: print([t.name for t in (await c.list_tools()).tools])
asyncio.run(m())"
# 떠 있는 엔드포인트를 직접 찔러 본다 (Spring step05 교훈)
curl -s -i -X POST localhost:8092/mcp -H "Accept: application/json, text/event-stream" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'
python -m pytest tests/test_mcp_tools.py
# Claude Code 에 붙이기: .mcp.json 에 {"type": "http", "url": "http://localhost:8092/mcp"}
```

## 실제로 돌려본 결과 (2026-12-03)

| 확인 | 결과 |
| --- | --- |
| 기동 로그 | `StreamableHTTP session manager started` → `Application startup complete` (REST 와 같은 프로세스·포트) |
| `curl -X POST /mcp` initialize | ✅ 200, `content-type: text/event-stream`, `mcp-session-id` 헤더, `serverInfo.name = support-python`, `instructions` 그대로 |
| Python MCP 클라이언트 `tools/list` | ✅ 툴 4개. 입력 스키마 `ticketId` integer / `customerName` string / `orderId` integer, 설명은 `Field(description=...)` |
| `get_ticket(3)`, `list_open_tickets`, `get_customer_orders("김민수")`, `get_order_status(1001)` | ✅ 정상 (DB 의 실제 값. 김민수 주문 1001·1002, 1001 = DELAYED·`orderedAt` 2026-11-21) |
| `get_ticket(999)`, `get_order_status(9999)` | ✅ `is_error=True` + "Error executing tool get_ticket: 문의를 찾을 수 없습니다. id=999" / "...: 주문 9999 를 찾을 수 없습니다" |
| `POST /mcp/` (끝에 슬래시) | 307 → `/mcp` (FastAPI 의 슬래시 정리) |
| `Host: evil.example:8092` | 421 `Invalid Host header` (DNS rebinding 방어) |
| 없는 경로 `GET /nope` | 404 `{"detail":"Not Found"}` — MCP 를 붙여도 FastAPI 404 모양 그대로 |
| `python -m pytest tests/test_mcp_tools.py` | ✅ 3개 (in-memory 클라이언트, DB 없이) |
| Claude Code 연결 | ⏭️ 이번에는 확인 안 함 (Spring 판은 `.mcp.json` 으로 확인) |

## 실습 과제

- [ ] 툴 하나 추가: `get_ticket_with_orders(ticketId)` — 문의 + 그 고객 주문 + `order_facts` (02 practice ex02 의 FastAPI 판)
- [ ] 툴에 `annotations=ToolAnnotations(readOnlyHint=True)` 붙이기 → 클라이언트에 "조회 전용" 을 알리는 표준 힌트. `tools/list` 결과에서 확인
- [ ] description 을 "조회" 한 단어로 바꾸고 Claude Code 가 툴을 제대로 고르는지 비교 (02 ex04)
- [ ] 인자 이름을 snake_case(`ticket_id`) 로 바꾸면 `tools/list` 스키마가 어떻게 바뀌나? Spring 서버와 같은 클라이언트 코드로 둘 다 부를 수 있나?
- [ ] `/mcp` 에 토큰 인증 붙이기 (`MCPServer(auth=AuthSettings(...), token_verifier=...)`)

## 다음

→ [Step 06](step06-document-ingest.md). FAQ·규정 문서 등록 (청킹, 임베딩, pgvector)
