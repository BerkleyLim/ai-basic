"""
고객지원 MCP 서버 — 문의 조회 / 주문 조회 툴을 MCP 표준으로 제공 (독립 프로젝트)

배우는 것
- 앱 안에 있던 툴(02-tool-calling-mcp/01_tool_loop.py)을 **별도 서버**로 분리한 것.
- 한 번 만들면 Claude Code, Codex, 우리 앱(Python / Spring) 등 **어떤 MCP 클라이언트든** 연결해서 쓴다.
- 툴 스키마는 함수의 타입 힌트 + docstring 으로 자동 생성된다 (Spring 의 @RequestMapping + DTO 처럼).

두 가지 실행 방식 (transport)
- stdio (기본): 클라이언트가 이 파일을 **자식 프로세스로 실행**하고 stdin/stdout 으로 JSON-RPC 를 주고받는다.
    → print() 로 stdout 에 찍으면 프로토콜이 깨진다. 로그는 stderr 로.
    → Claude Code(.mcp.json), Codex(.codex/config.toml) 가 이 방식으로 붙는다.
- http: **서버를 포트에 띄워 두고** 여러 클라이언트가 붙는다 (Streamable HTTP). 운영에서 공용 서버로 둘 때.

실행 (저장소 루트에서, conda activate ai-basic)
    python 02-tool-calling-mcp/mcp_server/server.py                    # stdio (직접 실행하면 입력 대기로 멈춤 → Ctrl+C)
    python 02-tool-calling-mcp/mcp_server/server.py --http             # http://127.0.0.1:8765/mcp
    python 02-tool-calling-mcp/mcp_server/server.py --http --port 9000
"""

import argparse
import logging
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import support_data

logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="[support-mcp] %(message)s")
log = logging.getLogger(__name__)


def _find(fn, *args):
    """'없음' 은 예상된 에러 → ToolError 로 던져야 메시지가 클라이언트(LLM)에 전달된다.
    그 외 예외는 SDK 가 메시지를 숨기고 "Error executing tool" 만 보낸다 (내부 정보 유출 방지)."""
    try:
        return fn(*args)
    except LookupError as e:
        raise ToolError(str(e)) from e


server = MCPServer(
    name="support",
    instructions="고객지원 문의와 주문을 조회하는 툴. 조회만 가능하고 수정은 할 수 없다.",
)


@server.tool()
def get_ticket(ticket_id: int) -> dict:
    """고객 문의 1건을 ID 로 조회한다. 문의 내용, 고객 이름, 상태를 돌려준다."""
    log.info("get_ticket ticket_id=%s", ticket_id)
    return _find(support_data.get_ticket, ticket_id)


@server.tool()
def list_open_tickets() -> list[dict]:
    """아직 처리되지 않은(OPEN) 문의 목록을 조회한다. 문의 ID, 고객 이름, 제목만 돌려준다."""
    log.info("list_open_tickets")
    return support_data.list_open_tickets()


@server.tool()
def get_order_status(order_id: int) -> dict:
    """주문번호로 주문 1건의 상품, 수량, 배송 상태를 조회한다."""
    log.info("get_order_status order_id=%s", order_id)
    return _find(support_data.get_order_status, order_id)


@server.tool()
def get_customer_orders(customer_name: str) -> list[dict]:
    """고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문/배송/환불 문의에 사용."""
    log.info("get_customer_orders customer_name=%s", customer_name)
    return support_data.get_customer_orders(customer_name)


def main() -> None:
    parser = argparse.ArgumentParser(description="고객지원 MCP 서버")
    parser.add_argument("--http", action="store_true", help="Streamable HTTP 로 실행 (기본은 stdio)")
    parser.add_argument("--host", default=os.getenv("SUPPORT_MCP_HOST", "127.0.0.1"),
                        help="0.0.0.0 으로 열면 외부에서 접속 가능 → 인증 없이는 열지 말 것")
    parser.add_argument("--port", type=int, default=int(os.getenv("SUPPORT_MCP_PORT", "8765")))
    args = parser.parse_args()

    if args.http:
        log.info("start streamable-http http://%s:%s/mcp", args.host, args.port)
        server.run("streamable-http", host=args.host, port=args.port)
    else:
        log.info("start stdio")
        server.run()


if __name__ == "__main__":
    main()
