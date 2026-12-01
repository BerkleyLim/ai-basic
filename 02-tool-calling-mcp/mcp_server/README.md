# mcp_server — 고객지원 MCP 서버 (02 단계)

> 문의 조회 / 주문 조회 툴을 **MCP 표준**으로 제공하는 독립 서버.
> Claude Code, Codex, 우리 앱(Python, 이후 Spring) 이 **같은 서버**를 붙여 쓴다.
> 배경 개념과 학습 예제: [02-tool-calling-mcp](../README.md) · 상태: ✅ 동작 확인 (2026-12-01)

## 왜 따로 두나

```mermaid
flowchart LR
    subgraph CLIENTS["클라이언트 (LLM 을 가진 쪽)"]
        APP["우리 앱 + 자체 LLM<br/>(03_mcp_local_llm.py)"]
        CC["Claude Code"]
        CX["Codex"]
        SP["Spring 앱<br/>(step05 예정)"]
    end
    S["mcp_server (support)<br/>:8765/mcp 또는 stdio"]
    D[("업무 데이터<br/>지금: support_data.py 샘플<br/>다음: Spring API / DB")]
    APP --> S
    CC --> S
    CX --> S
    SP -.-> S
    S --> D
```

- 툴은 **한 곳에서 관리**하고, 쓰는 쪽은 몇 개든 붙인다 → 사내 공통 API 서버와 같은 위치.
- 앱과 따로 **배포·재시작·로그 확인**이 된다 → 운영에서 MCP 서버는 하나의 서비스다.

## 파일

| 파일 | 역할 | Spring 로 치면 |
| --- | --- | --- |
| [`server.py`](server.py) | MCP 서버, 툴 4개, stdio / HTTP 실행 | `@RestController` + `main()` |
| [`support_data.py`](support_data.py) | 샘플 문의 3건 + 주문 3건, 조회 함수 | Repository / Service |

## 툴 목록

| 툴 | 입력 | 하는 일 | 없을 때 |
| --- | --- | --- | --- |
| `get_ticket` | `ticket_id: int` | 문의 1건 (고객, 제목, 내용, 상태) | `is_error` + "찾을 수 없습니다" |
| `list_open_tickets` | 없음 | 처리 안 된 문의 목록 | 빈 목록 |
| `get_order_status` | `order_id: int` | 주문 1건 (상품, 수량, 배송 상태) | `is_error` + "찾을 수 없습니다" |
| `get_customer_orders` | `customer_name: str` | 고객의 주문 목록 | 빈 목록 |

**조회만 한다.** 수정·삭제 툴은 일부러 없다 (LLM 이 잘못 골라도 데이터가 바뀌지 않게).

## 실행 — 두 가지 방식

저장소 루트에서, `conda activate ai-basic` 한 상태로.

| 방식 | 명령 | 누가 띄우나 | 언제 |
| --- | --- | --- | --- |
| **stdio** (기본) | `python 02-tool-calling-mcp/mcp_server/server.py` | **클라이언트가** 자식 프로세스로 실행 | 내 PC 에서 Claude Code / Codex 에 붙일 때 |
| **HTTP** (Streamable HTTP) | `python 02-tool-calling-mcp/mcp_server/server.py --http` | **내가** 서버로 띄워 둠 (`:8765/mcp`) | 여러 클라이언트·여러 PC 가 공용으로 쓸 때 (운영) |

```bash
# HTTP 로 띄우기
python 02-tool-calling-mcp/mcp_server/server.py --http                 # http://127.0.0.1:8765/mcp
python 02-tool-calling-mcp/mcp_server/server.py --http --port 9000     # 포트 변경 (또는 SUPPORT_MCP_PORT)

# 확인 (다른 터미널)
python 02-tool-calling-mcp/02_mcp_client.py --http         # 툴 목록 + 호출
python 02-tool-calling-mcp/02_mcp_client.py                # stdio 로 확인 (서버를 안 띄워도 됨)

# 종료: 서버 터미널에서 Ctrl+C  (또는 lsof -ti tcp:8765 | xargs kill)
```

> stdio 로 직접 실행하면 아무 출력 없이 **입력 대기로 멈춰 있는 게 정상**이다 (클라이언트가 말 걸기를 기다림). Ctrl+C 로 끈다.

## 클라이언트 연결 설정

| 클라이언트 | 설정 파일 | 방식 | 처음 한 번 |
| --- | --- | --- | --- |
| Claude Code | [`/.mcp.json`](../../.mcp.json) | stdio | `claude` 실행 → 프로젝트 MCP **승인** → `/mcp` 로 확인 |
| Codex | [`/.codex/config.toml`](../../.codex/config.toml) `[mcp_servers.support]` | stdio | 프로젝트 **신뢰(trust)** → `codex mcp list` 로 확인 |
| 우리 앱 (Python) | 코드 (`StdioServerParameters` 또는 URL) | stdio / HTTP | 없음 |

HTTP 서버에 붙이고 싶으면 (서버를 먼저 `--http` 로 띄운 상태에서):

```json
// .mcp.json (Claude Code)
{ "mcpServers": { "support": { "type": "http", "url": "http://127.0.0.1:8765/mcp" } } }
```

```toml
# .codex/config.toml (Codex)
[mcp_servers.support]
url = "http://127.0.0.1:8765/mcp"
```

## 실제로 확인한 것 (2026-12-01)

| 클라이언트 | 방식 | 호출 | 결과 |
| --- | --- | --- | --- |
| `02_mcp_client.py` | stdio | 툴 목록, `get_ticket(3)`, `get_order_status(9999)` | ✅ 4개 / 정상 / `is_error=True` |
| `02_mcp_client.py --http` | **HTTP :8765** | 같음 | ✅ 같음, 서버 로그에 `POST /mcp 200` |
| `03_mcp_local_llm.py` (Ollama) | stdio | `get_ticket(3)`, `get_customer_orders` | ✅ |
| Claude Code | stdio | `get_ticket(3)`, `get_order_status(1001)` | ✅ "박준호 / 단체 주문", "무선 이어폰, 배송지연" |
| Codex | stdio | `get_ticket(3)` | ✅ "박준호 — 단체 주문" (비대화 모드는 툴 승인 옵션 필요) |

## 운영 관점

| 항목 | 지금 | 운영에서는 |
| --- | --- | --- |
| 데이터 | `support_data.py` 샘플 | Spring API 호출 또는 DB **읽기 전용 계정** |
| 인증 | 없음 (`127.0.0.1` 에서만 열림) | HTTP 로 열 때 **토큰 인증** + 사내망만 (`0.0.0.0` 으로 그냥 열지 않기) |
| 권한 | 모두 조회 가능 | 상담원 권한별로 **서버에서** 필터 (프롬프트로 막지 않는다) |
| 로그 | stderr 한 줄씩 (`get_ticket ticket_id=3`) | 누가·어떤 툴·어떤 인자·결과 건수·지연시간 → 감사 로그 |
| 에러 | "없음" 은 `ToolError` 로 메시지 전달, 그 외는 SDK 가 숨김 | 같음 + 에러율 지표 |
| 배포 | 직접 실행 | 컨테이너 / systemd 서비스, 헬스체크 |

## 자주 막히는 것

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| Claude Code `/mcp` 에 `support` 가 pending / 안 보임 | 프로젝트 MCP 승인 안 함 | `claude` 실행 후 승인, 또는 `/mcp` 에서 활성화 |
| `codex mcp list` 에 없음 | 프로젝트 신뢰 안 함 | Codex 에서 이 프로젝트 trust |
| `ModuleNotFoundError: mcp` | conda 환경 아님 | `conda activate ai-basic` / 설정의 python 경로 확인 |
| `No module named 'mcp.server.fastmcp'` | 예전(1.x) 자료 코드 | mcp 2.x 는 `from mcp.server.mcpserver import MCPServer` |
| 연결 직후 끊김, JSON 파싱 에러 | 서버 코드에서 `print()` → stdout 오염 | 로그는 `logging` (stderr) 으로 |
| HTTP `address already in use` | 8765 사용 중 | `lsof -nP -iTCP:8765 -sTCP:LISTEN` / `--port` 변경 |
| 툴 에러가 "Error executing tool" 만 나옴 | 예상 못 한 예외 (메시지 숨김) | 예상된 에러는 `ToolError` 로 던지기 |

## 다음

- [ ] 데이터 소스를 Spring API (`GET /tickets/{id}`) 로 바꾸기 → 기존 백엔드 API 를 MCP 로 감싸는 실무 패턴
- [ ] HTTP 모드에 토큰 인증 붙이기
- [ ] Dockerfile + docker compose 서비스로 띄우기 (헬스체크 포함)
- [ ] Spring step05: Spring 쪽에서 이 서버의 툴 쓰기 (또는 Spring 으로 MCP 서버 만들기 비교)
