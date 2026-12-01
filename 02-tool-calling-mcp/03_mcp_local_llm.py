"""
03. 자체 LLM + MCP — 우리 앱이 MCP 호스트가 된다 (폐쇄망 구조)

배우는 것
- Claude Code 같은 도구가 하던 일을 **우리 코드가** 한다:
    MCP 서버에서 툴 목록 받기 → LLM(Ollama) 툴 형식으로 변환 → LLM 이 고르면 MCP 로 호출 → 결과를 LLM 에.
- 01_tool_loop.py 와 루프는 똑같다. 다른 건 **툴 정의와 실행이 MCP 서버에 있다**는 것.
  → 툴을 고쳐도 앱은 안 바뀐다. 다른 앱(Spring, Claude Code)도 같은 서버를 쓴다.
- 외부 API 를 못 쓰는 환경에서는 이 구조가 기본이다: 사내 LLM + 사내 MCP 서버 + 우리 앱.

준비: Ollama 실행 + qwen2.5:7b
실행: python 02-tool-calling-mcp/03_mcp_local_llm.py
      python 02-tool-calling-mcp/03_mcp_local_llm.py "처리 안 된 문의 목록 보여줘"
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from mcp import Client, StdioServerParameters
from openai import OpenAI

load_dotenv()

llm = OpenAI(
    base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama",
)
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")
MAX_TURNS = 5

SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(Path(__file__).resolve().parents[1] / "support-mcp-server" / "server.py")],
)

SYSTEM = (
    "너는 고객지원 상담원을 돕는 어시스턴트다. 문의와 주문 정보는 반드시 툴로 조회해서 답한다. "
    "툴 결과에 없는 내용은 지어내지 말고 '확인 필요' 라고 쓴다. 짧은 한국어로 답한다."
)


def to_openai_tool(tool) -> dict:
    """MCP 툴 정의 → OpenAI 호환 API 의 tools 형식. (어댑터: 규격 변환만 한다)"""
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description or "", "parameters": tool.input_schema},
    }


def text_of(result) -> str:
    return "\n".join(c.text for c in result.content if c.type == "text")


async def main(question: str) -> None:
    async with Client(SERVER) as mcp:
        # 1. MCP 서버에서 툴 목록을 받아 LLM 형식으로 변환 (툴을 코드에 하드코딩하지 않는다)
        mcp_tools = (await mcp.list_tools()).tools
        tools = [to_openai_tool(t) for t in mcp_tools]
        print(f"MCP 서버 툴: {[t.name for t in mcp_tools]}")
        print(f"질문: {question}\n")

        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
        for turn in range(1, MAX_TURNS + 1):
            started = time.perf_counter()
            response = llm.chat.completions.create(model=MODEL, messages=messages, tools=tools)
            choice = response.choices[0]
            print(f"[{turn}회차] finish_reason={choice.finish_reason} ({time.perf_counter() - started:.1f}s)")

            if not choice.message.tool_calls:
                print(f"\n답변:\n{choice.message.content}")
                return

            messages.append(choice.message.model_dump(exclude_none=True))
            for call in choice.message.tool_calls:
                args = json.loads(call.function.arguments or "{}")
                # 2. 실행은 MCP 서버에 맡긴다 (01 에서는 여기서 함수를 직접 불렀다)
                result = await mcp.call_tool(call.function.name, args)
                content = text_of(result)
                print(f"  → MCP 호출: {call.function.name}({args}) is_error={result.is_error}")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})

        print(f"⚠️ {MAX_TURNS}회 안에 끝나지 않아 중단")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "이지은 고객 주문 배송 상태 알려줘"))
