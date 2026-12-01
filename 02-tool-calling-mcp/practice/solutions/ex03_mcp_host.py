"""[정답] 실습 3: 우리 앱을 MCP 호스트로 — MCP 서버의 툴을 자체 LLM 에 연결

정답본: ../../03_mcp_local_llm.py 와 같은 흐름
할 일: TODO 를 채워서 "처리 안 된 문의 목록 보여줘" 에 LLM 이 MCP 툴로 답하게 만든다.
       (Claude Code 가 내부에서 하는 일을 우리 코드로. 폐쇄망 운영 구조)
막히면: ../03_mcp_local_llm.py 참고 (정답 코드)
준비: Ollama 실행, qwen2.5:7b
실행: python 02-tool-calling-mcp/practice/solutions/ex03_mcp_host.py
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from openai import OpenAI

llm = OpenAI(base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"), api_key="ollama")
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")

# TODO 1: mcp_server/server.py 를 자식 프로세스로 실행하는 설정
#   command=sys.executable, args=[서버 파일 경로 문자열]
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(Path(__file__).resolve().parents[2] / "mcp_server" / "server.py")],
)


def to_openai_tool(tool) -> dict:
    """MCP 툴 정의 → OpenAI 호환 tools 형식."""
    # TODO 2: tool.name, tool.description, tool.input_schema 를 아래 형식에 맞게 넣기
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description or "", "parameters": tool.input_schema},
    }


async def main() -> None:
    async with Client(SERVER) as mcp:
        # TODO 3: MCP 서버에서 툴 목록을 받아 to_openai_tool 로 변환
        #   힌트: (await mcp.list_tools()).tools
        tools = [to_openai_tool(t) for t in (await mcp.list_tools()).tools]
        print("MCP 툴:", [t["function"]["name"] for t in tools])

        messages = [
            {"role": "system", "content": "고객지원 어시스턴트. 문의/주문은 반드시 툴로 조회한다. 짧은 한국어로."},
            {"role": "user", "content": "처리 안 된 문의 목록 보여줘"},
        ]
        for _ in range(5):
            response = llm.chat.completions.create(model=MODEL, messages=messages, tools=tools)
            message = response.choices[0].message
            if not message.tool_calls:
                print("답변:", message.content)
                return
            messages.append(message.model_dump(exclude_none=True))
            for call in message.tool_calls:
                args = json.loads(call.function.arguments or "{}")
                result = await mcp.call_tool(call.function.name, args)
                content = "".join(c.text for c in result.content if c.type == "text")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
                print(f"  → MCP 호출: {call.function.name}({args}) is_error={result.is_error}")


if __name__ == "__main__":
    asyncio.run(main())

# 도전: SERVER 를 "http://127.0.0.1:8765/mcp" 로 바꾸고, 다른 터미널에서
#       python 02-tool-calling-mcp/mcp_server/server.py --http 로 띄워서 같은 결과가 나오는지
