"""[정답] 실습 1: 안전장치가 있는 에이전트 루프 직접 짜기

정답본: 이 파일
할 일: TODO 를 채워서 (1) LLM 호출 한도 (2) 툴 호출 한도 (3) 툴을 글자로 쓴 응답 감지 (4) 실행 기록 을 넣는다.
툴은 MCP 없이 로컬 함수 2개 (02 의 샘플 데이터).
막히면: ../agent_kit.py 의 run_agent, 정답본: solutions/ex01_agent_loop.py
준비: Ollama qwen2.5:7b
실행: python 05-agent/practice/solutions/ex01_agent_loop.py
"""

import json
import os
import sys
import time
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "02-tool-calling-mcp" / "mcp_server"))
import support_data  # noqa: E402

llm = OpenAI(base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"), api_key="ollama")
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")

TOOLS = [
    {"type": "function", "function": {"name": "get_ticket", "description": "문의 1건 조회",
     "parameters": {"type": "object", "properties": {"ticket_id": {"type": "integer"}}, "required": ["ticket_id"]}}},
    {"type": "function", "function": {"name": "get_customer_orders", "description": "고객 이름으로 주문 목록 조회",
     "parameters": {"type": "object", "properties": {"customer_name": {"type": "string"}}, "required": ["customer_name"]}}},
]
HANDLERS = {"get_ticket": support_data.get_ticket, "get_customer_orders": support_data.get_customer_orders}

MAX_LLM_CALLS = 5
MAX_TOOL_CALLS = 4
trace: list[str] = []  # 운영 로그 대용


def run(task: str) -> str:
    messages = [{"role": "system", "content": "고객지원 에이전트. 정보는 툴로 조회한다. 한국어로 짧게 보고한다."},
                {"role": "user", "content": task}]
    llm_calls = tool_calls = 0
    while True:
        if llm_calls >= MAX_LLM_CALLS:
            trace.append("STOP max_llm_calls")
            return "(중단: LLM 한도)"

        t = time.perf_counter()
        msg = llm.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS).choices[0].message
        llm_calls += 1
        trace.append(f"llm#{llm_calls} {time.perf_counter() - t:.1f}s tool_calls={len(msg.tool_calls or [])}")

        if not msg.tool_calls:
            text = msg.content or ""
            if "<tool_call>" in text:
                trace.append("MALFORMED " + text[:40].replace("\n", " "))
                messages.append({"role": "assistant", "content": text})
                messages.append({"role": "user", "content": "툴 호출을 글자로 쓰지 말고 tools 기능으로 다시 호출해."})
                continue
            return text

        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            if tool_calls >= MAX_TOOL_CALLS:
                trace.append(f"SKIP {call.function.name} (툴 한도)")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": '{"error": "툴 호출 한도 초과"}'})
                continue
            args = json.loads(call.function.arguments or "{}")
            try:
                content = json.dumps(HANDLERS[call.function.name](**args), ensure_ascii=False)
            except Exception as e:  # noqa: BLE001
                content = json.dumps({"error": str(e)}, ensure_ascii=False)
            tool_calls += 1
            trace.append(f"tool {call.function.name}({call.function.arguments})")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": content})


answer = run("1번 문의 고객의 주문 배송 상태를 알려줘")
print("답변:", answer)
print("\n실행 기록:")
for line in trace:
    print(" -", line)

# 도전: MAX_TOOL_CALLS = 1 로 줄이면 어떻게 끝나나? 한도에 걸렸을 때 사용자에게 뭐라고 보여 줘야 할까?
