# 02. Tool Calling / MCP

> 목표: LLM 이 **내 서버의 함수**를 호출하게 만들고, 그 함수를 MCP 로 표준화해서 **여러 AI 클라이언트에 실제로 연결**한다.
> 선행: [01-llm-api](../01-llm-api/README.md), [Ollama 가이드](../docs/ollama.md), [개념 11~12](../00-concepts/README.md#11-tool-calling-function-calling)
> 상태: ✅ 예제 + 실습 (2026-12-01) · 자체 LLM(qwen2.5:7b) 기준으로 실행 확인


## 전체 그림 — 이번에 만든 것

```mermaid
flowchart LR
    subgraph CLIENTS["MCP 클라이언트 (툴을 쓰는 쪽)"]
        APP["03_mcp_local_llm.py<br/>(우리 앱 + Ollama)"]
        CC["Claude Code<br/>(.mcp.json)"]
        CX["Codex<br/>(.codex/config.toml)"]
    end
    subgraph SERVER["MCP 서버 (툴을 주는 쪽)"]
        S["mcp_server/server.py<br/>get_ticket · list_open_tickets<br/>get_order_status · get_customer_orders"]
        D[("support_data.py<br/>문의 · 주문 샘플")]
        S --> D
    end
    APP -- "stdio (JSON-RPC)" --> S
    CC -- "stdio" --> S
    CX -- "stdio" --> S
    APP -- "HTTP :11434" --> O["Ollama<br/>qwen2.5:7b"]
```

- **툴 서버는 하나**, 쓰는 쪽은 셋. 툴을 고치면 셋 다 바로 반영된다.
- 폐쇄망(외부 API 불가)에서는 Claude Code / Codex 를 못 쓴다 → **우리 앱 + 사내 LLM + 사내 MCP 서버** (`03`) 가 실제 운영 구조다.

## 핵심 개념

### Tool Calling 흐름

```mermaid
sequenceDiagram
    participant U as 상담원
    participant S as 내 코드
    participant L as LLM (Ollama)
    U->>S: "김민수 고객 주문 배송 상태 알려줘"
    S->>L: 질문 + 툴 목록 (이름, 설명, 입력 스키마)
    L-->>S: finish_reason=tool_calls<br/>get_customer_orders(customer_name="김민수")
    Note over S: 내 코드가 직접 실행 (LLM 은 실행 권한 없음)
    S->>L: role=tool: [{"item":"무선 이어폰","status":"배송지연"}, ...]
    L-->>S: finish_reason=stop "무선 이어폰: 배송지연 ..."
    S-->>U: 답변
```

- LLM 은 "이 함수를 이 인자로 불러줘" 라고 **요청만** 한다. 실행은 내 코드가 한다.
- `tool_calls` 가 오면 실행 → 결과를 `role=tool` 로 보냄 → `stop` 이 나올 때까지 반복 = **에이전트 루프의 기본형**.
- `description` 이 제일 중요하다. LLM 은 이 설명만 보고 **언제** 이 툴을 쓸지 고른다.

| | Claude API | OpenAI 호환 (Ollama / vLLM) |
| --- | --- | --- |
| 툴 정의 | `tools=[{name, description, input_schema}]` | `tools=[{type:"function", function:{name, description, parameters}}]` |
| 툴 요청 신호 | `stop_reason="tool_use"` | `finish_reason="tool_calls"` |
| 결과 돌려주기 | `role=user` 안의 `tool_result` 블록 | `role=tool` 메시지 + `tool_call_id` |

### MCP 는 왜? — 툴을 앱 밖으로 뺀다

| Tool Calling 만 (`01`) | MCP ([`mcp_server/`](mcp_server/README.md)) |
| --- | --- |
| 툴이 앱 코드 안에 있음 | 툴이 **별도 서버(프로세스)** |
| 그 앱에서만 사용 | Claude Code, Codex, 우리 앱 등 **어디서든 재사용** |
| 툴 스키마를 앱마다 손으로 | 서버가 스키마를 제공, 클라이언트는 `tools/list` 로 받아감 |

MCP 용어:

| 용어 | 뜻 | 이번 실습에서 |
| --- | --- | --- |
| MCP 서버 | 툴을 제공하는 프로그램 | [`mcp_server/server.py`](mcp_server/README.md) |
| MCP 클라이언트 / 호스트 | 서버에 붙어서 툴을 쓰는 프로그램 (LLM 을 가진 쪽) | Claude Code, Codex, `03_mcp_local_llm.py` |
| stdio | 클라이언트가 서버를 **자식 프로세스로 실행**해 stdin/stdout 으로 대화 | 이번 실습 방식 (서버를 따로 안 띄움) |
| Streamable HTTP | 서버를 **HTTP 서비스로 띄워** 여러 클라이언트가 붙는 방식 | 운영에서 공용 서버로 둘 때 (다음 단계) |
| `tools/list`, `tools/call` | 툴 목록 조회 / 툴 호출 | `02_mcp_client.py` 에서 손으로 해 봄 |

> 비유: MCP 서버 = **사내 공통 API 서버**, MCP = 그 API 의 **표준 규격(OpenAPI 같은 것)**. 클라이언트마다 따로 연동하지 않는다.

## 실습 시나리오 (노트 인용)

> "문의 조회 / 문서 검색"을 툴로 → 에이전트
> — [노트: 학습 순서와 연결](../docs/notes/rag-support-assistant.md#이-저장소에서의-학습-순서와-연결)

상담원이 "이 고객 주문 어떻게 됐지?" 를 물으면 LLM 이 **문의 조회 / 주문 조회 툴**을 골라 부른다.
여기서 익힌 것을 Spring 프로젝트 step04 (주문 조회 툴), step05 (MCP 서버) 에 붙인다.

## 파일

| 파일 | 내용 | LLM |
| --- | --- | --- |
| [`01_tool_loop.py`](01_tool_loop.py) | 툴 정의 + tool_calls 루프를 **직접** 구현 | Ollama |
| [`mcp_server/`](mcp_server/README.md) | **MCP 서버**: `server.py` (툴 4개, stdio / HTTP), `support_data.py` (샘플 데이터) | - |
| [`02_mcp_client.py`](02_mcp_client.py) | MCP 클라이언트: 툴 목록 보기, 손으로 호출 (LLM 없음) | - |
| [`03_mcp_local_llm.py`](03_mcp_local_llm.py) | **우리 앱이 MCP 호스트**: MCP 툴 → Ollama 에 넘기고 → MCP 로 실행 | Ollama |
| [`04_langchain_compare.py`](04_langchain_compare.py) | `01` 과 같은 일을 **LangChain** 으로 → [LangChain 문서](../docs/langchain.md) | Ollama |
| [`/.mcp.json`](../.mcp.json) | Claude Code 연결 설정 | |
| [`/.codex/config.toml`](../.codex/config.toml) | Codex 연결 설정 (`[mcp_servers.support]`) | |

## 실행

```bash
conda activate ai-basic          # Ollama 도 켜져 있어야 함 (brew services start ollama)

python 02-tool-calling-mcp/01_tool_loop.py "김민수 고객 주문 배송 상태 알려줘"
python 02-tool-calling-mcp/02_mcp_client.py
python 02-tool-calling-mcp/03_mcp_local_llm.py "처리 안 된 문의 목록 보여줘"
python 02-tool-calling-mcp/04_langchain_compare.py "김민수 고객 주문 배송 상태 알려줘"
```

## 실습 (`practice/`) — 내가 직접 입력해서 만들기

예제(01~04)와 `mcp_server/` 를 읽은 뒤, 실습 파일의 `TODO` 를 **직접 타이핑해서** 채운다.
막히면 정답본: [`practice/solutions/`](practice/solutions/) (먼저 보지 말 것)

| 순서 | 실습 | 할 일 | LLM | 정답본 |
| --- | --- | --- | --- | --- |
| 1 | [`ex01_tool_loop.py`](practice/ex01_tool_loop.py) | 툴 스키마, 이름→함수 연결, tool_calls 루프 직접 짜기 | Ollama | `solutions/ex01_tool_loop.py` (= `01_tool_loop.py` 흐름) |
| 2 | [`ex02_mcp_server.py`](practice/ex02_mcp_server.py) | **MCP 툴 만들기**: `get_ticket_with_orders` 로 "문의 → 그 고객의 주문" 을 한 번에 (7B 가 두 단계를 못 잇던 문제 해결). 자가 점검 ✅ 4개 | - | `solutions/ex02_mcp_server.py` |
| 3 | [`ex03_mcp_host.py`](practice/ex03_mcp_host.py) | 우리 앱을 MCP 호스트로: MCP 툴 → LLM 형식 변환, MCP 로 실행 | Ollama | `solutions/ex03_mcp_host.py` (= `03_mcp_local_llm.py` 흐름) |
| 4 | [`ex04_tool_description.py`](practice/ex04_tool_description.py) | (실험) 툴 description 을 바꾸면 LLM 의 툴 선택이 바뀌는지 | Ollama | `solutions/ex04_tool_description.py` (설명 예시) |
| 5 | [`ex05_my_mcp_server.py`](practice/ex05_my_mcp_server.py) | **MCP 서버를 처음부터**: FAQ 서버 만들고 stdio / HTTP / **Claude Code 에 직접 붙이기** | - | `solutions/ex05_my_mcp_server.py` |

```bash
python 02-tool-calling-mcp/practice/ex01_tool_loop.py
python 02-tool-calling-mcp/practice/ex02_mcp_server.py           # 자가 점검 출력이 전부 ✅ 면 성공
python 02-tool-calling-mcp/practice/ex03_mcp_host.py
python 02-tool-calling-mcp/practice/ex04_tool_description.py
python 02-tool-calling-mcp/practice/ex05_my_mcp_server.py --check  # 자식 프로세스로 띄워 점검
python 02-tool-calling-mcp/practice/ex05_my_mcp_server.py --http   # :8766 HTTP 서버
```

> 실습을 다 풀면 Claude Code 에서 `practice-reviewer` 에이전트에게 "02 실습 리뷰해줘" 라고 하면 정답과 비교해 힌트 위주로 봐 준다.

## Claude Code / Codex 에 연결하기

> 서버 자체의 실행 방식(stdio / HTTP), 툴 목록, 운영 관점은 [mcp_server/README.md](mcp_server/README.md).

### Claude Code

설정은 저장소 루트의 [`.mcp.json`](../.mcp.json) (이미 들어 있음):

```json
{
  "mcpServers": {
    "support": {
      "command": "${HOME}/miniconda3/envs/ai-basic/bin/python",
      "args": ["02-tool-calling-mcp/mcp_server/server.py"]
    }
  }
}
```

1. 이 저장소에서 `claude` 실행 → "이 프로젝트의 MCP 서버를 쓸까요?" 에서 **승인** (보안상 프로젝트 MCP 는 처음에 직접 승인해야 켜진다)
2. 확인: `claude mcp list` → `support: ... ✔ Connected`, 또는 대화창에서 `/mcp`
3. 질문: "support MCP 로 3번 문의 조회해줘" → 툴 호출 허락 → 답변

### Codex

설정은 [`.codex/config.toml`](../.codex/config.toml) 의 `[mcp_servers.support]` (이미 들어 있음). 공개 저장소라 내 PC 절대경로를 안 쓰려고 `sh -c` 로 `$HOME` 을 펼친다.

1. Codex 에서 이 프로젝트를 **신뢰(trust)** → 그래야 프로젝트의 `.codex/config.toml` 이 적용된다
2. 확인: `codex mcp list` 에 `support` 가 보이면 OK
3. 질문: "support MCP 로 3번 문의 조회해줘" → 툴 호출 승인 → 답변

## 실제로 돌려본 결과 (M2 24GB, qwen2.5:7b)

| 파일 / 클라이언트 | 질문 | 툴 호출 | 결과 |
| --- | --- | --- | --- |
| `01` 직접 구현 | 김민수 고객 주문 배송 상태 | `get_customer_orders("김민수")` | ✅ 배송지연 / 배송완료 (6.7s + 11.3s) |
| `01` 직접 구현 | 주문 9999 상태 | `get_order_status(9999)` → 에러 | ✅ "찾을 수 없습니다. 확인 필요" |
| `01` 직접 구현 | 1번 문의 고객의 주문 상태 | `get_ticket(1)` **한 번만** | ⚠️ 주문 조회까지 이어가지 않음 (아래) |
| `02` MCP 클라이언트 | (손으로) `get_ticket(3)`, `get_order_status(9999)` | | ✅ 툴 4개 목록, 정상 / `is_error=True` (stdio, **HTTP 둘 다**) |
| `03` 우리 앱 + MCP | 이지은 고객 주문 배송 상태 | `get_customer_orders("이지은")` | ✅ 노트북 파우치 배송중 |
| `03` 우리 앱 + MCP | 처리 안 된 문의 목록 | `list_open_tickets()` | ✅ 3건 |
| Claude Code | 3번 문의 이름·제목 | `support/get_ticket` | ✅ "박준호 / 단체 주문" |
| Codex | 3번 문의 이름·제목 | `support/get_ticket` | ✅ "박준호 — 단체 주문" |
| `04` LangChain | 김민수 고객 주문 배송 상태 | `get_customer_orders("김민수")` | ✅ 01 과 같은 답 (17.9s) |

## 관찰한 것 (운영에 중요)

1. **작은 모델은 여러 단계를 잘 못 잇는다.** "1번 문의 고객의 주문" 은 `get_ticket(1)` → 고객 이름 확인 → `get_customer_orders` 두 단계가 필요한데, 7B 모델은 첫 단계 후 "주문번호를 알려주세요" 로 끝냈다.
   - 대응: 툴을 업무 단위로 묶기 (예: `get_ticket_with_orders`), system 프롬프트에 순서 안내, 더 큰 모델, 평가셋으로 확인.
2. **MCP SDK 는 예상 못 한 예외의 메시지를 숨긴다** (`Error executing tool get_order_status` 만 전달, 내부 정보 유출 방지).
   - "없음" 같은 예상된 에러는 `ToolError` 로 던져야 메시지가 LLM 에 간다.
3. **LangChain 은 기본 설정에서 툴 예외가 나면 앱이 죽는다.** `ToolException` + `handle_tool_error=True` 로 처리해야 했다. → 프레임워크를 써도 에러 설계는 내 몫.
4. **라이브러리 버전 충돌**: `langchain-mcp-adapters` (LangChain ↔ MCP 연결) 가 아직 `mcp<2` 만 지원 → 설치하면 mcp 2.x 가 1.x 로 내려간다. 그래서 설치하지 않았다. (폐쇄망 반입 때도 이런 의존성 충돌을 미리 확인해야 한다)
5. **mcp 2.x 에서 이름이 바뀌었다**: 예전 자료의 `FastMCP` → 지금은 `MCPServer` (`from mcp.server.mcpserver import MCPServer`). 2025년 자료를 볼 때 주의.
6. stdio 서버에서 `print()` 를 쓰면 프로토콜이 깨진다 → 로그는 **stderr** 로.
7. **툴 description 이 선택을 바꾼다** (`practice/ex04`, 정답본으로 실행): 이름이 애매한 툴 `lookup_a`(문의) / `lookup_b`(고객 주문) 에
   - 설명이 "조회한다." 뿐일 때: "이지은 고객이 뭐 샀는지" → **툴을 안 씀** (주문 툴인지 모름). 나머지 두 질문은 파라미터 이름(`id`/`name`)으로 맞힘.
   - 설명을 "고객 이름으로 주문 목록과 배송 상태… 주문, 구매 내역을 물을 때" 로 쓰니 → `lookup_b("이지은")` 정확히 호출.
   - → description 은 API 문서이자 프롬프트다. "언제 쓰는지" 까지 적는다.

## 더 해 볼 것

- [ ] 위 `practice/` 1~5 풀기
- [ ] ex02 에서 만든 `get_ticket_with_orders` 를 `mcp_server/server.py` 에 옮기고 `03` 으로 "1번 문의 고객의 주문" 이 한 번에 되는지
- [ ] `mcp_server/server.py` 에 툴을 추가하고 Claude Code 에서 `/mcp` 로 보이는지 확인
- [ ] MCP 서버 파일 경로를 일부러 틀리게 → Claude Code / Codex 에서 어떤 에러가 보이는지 (운영 장애 연습)
- [ ] (도전) 데이터 소스를 `mcp_server/support_data.py` 대신 Spring API (`GET /tickets/{id}`) 호출로 바꾸기 → 기존 백엔드 API 를 MCP 로 감싸는 실무 패턴

## 체크리스트

- [x] tool_calls → role=tool 루프를 직접 구현하고 흐름을 설명할 수 있다
- [x] MCP 서버를 만들어 Claude Code / Codex / 우리 앱에서 툴이 호출되는 것을 확인
- [x] LangChain 이 무엇을 대신 해 주는지 직접 구현과 비교
- [ ] 툴 description 을 바꾸면 LLM 의 툴 선택이 달라지는 것을 확인
- [ ] 기존 Java/Node 서버 API 를 MCP 툴로 감싸는 방법 이해 ([연동 가이드](../docs/integration-java-node.md))

## 다음 단계

→ Spring step04 (주문 조회 툴), step05 (MCP 서버, Streamable HTTP) · [03. 임베딩 / 벡터 DB](../03-embedding-vectordb/README.md)
