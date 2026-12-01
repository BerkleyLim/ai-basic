"""[정답] 실습 2: 내 MCP 툴 만들기 — 7B 모델이 못 하던 "문의 → 그 고객의 주문" 을 툴 하나로

배경: "1번 문의 고객의 주문 상태" 는 get_ticket → get_customer_orders 두 단계가 필요한데,
      7B 모델은 첫 단계에서 멈췄다 (README 관찰 1). → 업무 단위로 툴을 묶어서 한 번에 해결한다.

정답본: 이 파일
할 일: TODO 를 채우고 실행 → 아래 '자가 점검' 이 전부 ✅ 가 되면 성공.
막히면: ../mcp_server/server.py 참고 (MCPServer, @server.tool(), ToolError)
실행: python 02-tool-calling-mcp/practice/solutions/ex02_mcp_server.py
      (서버를 따로 안 띄운다. MCP 클라이언트가 이 서버 객체에 같은 프로세스 안에서 바로 붙는다)
"""

import asyncio
import sys
from pathlib import Path

from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mcp_server"))
import support_data  # noqa: E402

# TODO 1: 이름이 "practice" 인 MCPServer 만들기
server = MCPServer(name="practice")


@server.tool()
def get_ticket_with_orders(ticket_id: int) -> dict:
    """문의 ID 로 문의 내용과 그 고객의 주문 목록·배송 상태를 한 번에 조회한다.
    "N번 문의 고객의 주문" 처럼 문의와 주문을 같이 봐야 할 때 사용."""
    try:
        ticket = support_data.get_ticket(ticket_id)
    except LookupError as e:
        raise ToolError(str(e)) from e  # 이유가 클라이언트(LLM)까지 전달된다

    orders = support_data.get_customer_orders(ticket["customer_name"])

    return {"ticket": ticket, "orders": orders}


# ── 자가 점검 (수정하지 않아도 됨) ─────────────────────────────────────
async def check() -> None:
    async with Client(server) as client:  # 같은 프로세스 안에서 MCP 로 연결
        tools = (await client.list_tools()).tools
        tool = next((t for t in tools if t.name == "get_ticket_with_orders"), None)
        print(("✅" if tool else "❌"), "툴 목록에 get_ticket_with_orders 가 있다")
        print(("✅" if tool and tool.description else "❌"), "description 이 있다:", tool.description if tool else "")

        result = await client.call_tool("get_ticket_with_orders", {"ticket_id": 1})
        text = "".join(c.text for c in result.content if c.type == "text")
        print(("✅" if not result.is_error and "무선 이어폰" in text else "❌"), "1번 문의 → 김민수 고객 주문(무선 이어폰)까지 나온다")

        result = await client.call_tool("get_ticket_with_orders", {"ticket_id": 999})
        text = "".join(c.text for c in result.content if c.type == "text")
        print(("✅" if result.is_error and "찾을 수 없습니다" in text else "❌"), "없는 문의는 is_error + 이유가 전달된다:", text)


if __name__ == "__main__":
    asyncio.run(check())

# 도전: 완성한 툴을 ../mcp_server/server.py 에 옮기고 03_mcp_local_llm.py 로
#       "1번 문의 고객의 주문 상태 알려줘" 를 물어서 한 번에 답하는지 확인
