"""
02. MCP 클라이언트 — 내가 만든 MCP 서버에 붙어서 툴 목록 보기 / 직접 호출하기 (LLM 없음)

배우는 것
- MCP 클라이언트가 하는 일은 딱 두 가지: **툴 목록 조회(tools/list)** 와 **툴 호출(tools/call)**.
- Claude Code, Codex 도 내부에서 똑같이 한다. 여기서는 LLM 없이 손으로 해 본다.
- stdio 방식: 클라이언트가 서버 파일을 **자식 프로세스로 실행**해서 대화한다 (서버를 따로 띄울 필요 없음).
- 서버는 독립 프로젝트 support-mcp-server/ 에 있다.

HTTP 로 띄운 서버에 붙기:
    python support-mcp-server/server.py --http          # 터미널 1
    python 02-tool-calling-mcp/02_mcp_client.py --http  # 터미널 2

실행: python 02-tool-calling-mcp/02_mcp_client.py
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

# stdio: 서버 파일을 자식 프로세스로 실행 / http: 이미 떠 있는 서버 URL 로 접속
SERVER = (
    "http://127.0.0.1:8765/mcp"
    if "--http" in sys.argv
    else StdioServerParameters(
        command=sys.executable,  # 지금 실행 중인 python (conda ai-basic)
        args=[str(Path(__file__).resolve().parents[1] / "support-mcp-server" / "server.py")],
    )
)


def text_of(result) -> str:
    return "\n".join(c.text for c in result.content if c.type == "text")


async def main() -> None:
    async with Client(SERVER) as client:
        # 1. 툴 목록: 이름, 설명, 입력 스키마 (서버 함수의 타입 힌트 + docstring 에서 자동 생성)
        tools = (await client.list_tools()).tools
        print(f"접속: {'HTTP ' + SERVER if isinstance(SERVER, str) else 'stdio (자식 프로세스)'}")
        print(f"툴 {len(tools)}개")
        for t in tools:
            print(f"- {t.name}: {t.description}")
            print(f"    input_schema = {json.dumps(t.input_schema, ensure_ascii=False)}")

        # 2. 툴 직접 호출 (Claude Code 가 LLM 의 판단으로 하는 일을 손으로)
        print("\n▶ get_ticket(3)")
        result = await client.call_tool("get_ticket", {"ticket_id": 3})
        print(f"is_error={result.is_error}\n{text_of(result)}")

        # 3. 없는 데이터 → 서버 예외가 is_error=True 로 온다 (클라이언트는 죽지 않음)
        print("\n▶ get_order_status(9999)")
        result = await client.call_tool("get_order_status", {"order_id": 9999})
        print(f"is_error={result.is_error}\n{text_of(result)}")


if __name__ == "__main__":
    asyncio.run(main())
