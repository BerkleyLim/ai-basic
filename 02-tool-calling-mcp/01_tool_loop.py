"""
01. Tool Calling 루프 직접 구현 (자체 LLM, OpenAI 호환 API)

배우는 것
- LLM 은 "이 함수를 이 인자로 불러줘" 라고 **요청만** 한다. 실행은 내 코드가 한다.
- 흐름: 질문 + 툴 목록 → finish_reason="tool_calls" → 내가 실행 → 결과(role=tool)를 다시 보냄
        → finish_reason="stop" 이 나올 때까지 반복 (= 에이전트 루프의 기본형)
- 툴 정의(JSON 스키마) 의 description 을 보고 LLM 이 언제 어떤 툴을 쓸지 고른다.

준비: Ollama 실행 + `ollama pull qwen2.5:7b` (툴 호출 지원 모델)
실행: python 02-tool-calling-mcp/01_tool_loop.py
      python 02-tool-calling-mcp/01_tool_loop.py "김민수 고객 주문 상태 알려줘"
"""

import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# 샘플 데이터는 MCP 서버 프로젝트(support-mcp-server/)에 있다. 같은 함수를 툴로 쓴다.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support-mcp-server"))
import support_data  # noqa: E402

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama",
)
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")
MAX_TURNS = 5  # 무한 루프 방지 (운영에서도 반드시 상한을 둔다)

# ── 1. 툴 정의 = API 스펙. LLM 은 이것만 보고 판단한다 ─────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": "고객 문의 1건을 ID 로 조회한다. 문의 내용, 고객 이름, 상태를 돌려준다.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "integer", "description": "문의 ID"}},
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_orders",
            "description": "고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문/배송/환불 문의에 사용.",
            "parameters": {
                "type": "object",
                "properties": {"customer_name": {"type": "string", "description": "고객 이름 (예: 김민수)"}},
                "required": ["customer_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "주문번호로 주문 1건의 배송 상태를 조회한다.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "integer", "description": "주문번호"}},
                "required": ["order_id"],
            },
        },
    },
]

# ── 2. 툴 이름 → 실제 함수 (Spring 의 HandlerMapping 같은 것) ──────────
HANDLERS = {
    "get_ticket": support_data.get_ticket,
    "get_customer_orders": support_data.get_customer_orders,
    "get_order_status": support_data.get_order_status,
}


def run_tool(name: str, arguments_json: str) -> str:
    """LLM 이 요청한 툴을 실행하고 결과를 문자열(JSON)로 돌려준다. 에러도 LLM 에 알려준다."""
    handler = HANDLERS.get(name)
    if handler is None:
        return json.dumps({"error": f"없는 툴: {name}"}, ensure_ascii=False)
    try:
        args = json.loads(arguments_json or "{}")
        return json.dumps(handler(**args), ensure_ascii=False)
    except (LookupError, TypeError, ValueError) as e:
        # 예외를 던지지 않고 LLM 에 돌려주면, LLM 이 "찾을 수 없습니다" 라고 답할 수 있다.
        return json.dumps({"error": str(e)}, ensure_ascii=False)


SYSTEM = (
    "너는 고객지원 상담원을 돕는 어시스턴트다. 문의와 주문 정보는 반드시 툴로 조회해서 답한다. "
    "툴 결과에 없는 내용은 지어내지 말고 '확인 필요' 라고 쓴다. 짧은 한국어로 답한다."
)


def main(question: str) -> None:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    print(f"질문: {question}\n")

    for turn in range(1, MAX_TURNS + 1):
        started = time.perf_counter()
        response = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        choice = response.choices[0]
        elapsed = time.perf_counter() - started
        print(f"[{turn}회차] finish_reason={choice.finish_reason} ({elapsed:.1f}s)")

        # 3. 툴 호출 요청이 없으면 = 최종 답변
        if not choice.message.tool_calls:
            print(f"\n답변:\n{choice.message.content}")
            return

        # 4. LLM 의 요청(assistant 메시지)을 대화에 그대로 남기고
        messages.append(choice.message.model_dump(exclude_none=True))

        # 5. 요청된 툴을 내가 실행해서 결과를 role=tool 로 붙인다 (여러 개면 전부)
        for call in choice.message.tool_calls:
            result = run_tool(call.function.name, call.function.arguments)
            print(f"  → 툴 실행: {call.function.name}({call.function.arguments})")
            print(f"    결과: {result[:120]}{'...' if len(result) > 120 else ''}")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    print(f"⚠️ {MAX_TURNS}회 안에 끝나지 않아 중단")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "1번 문의 고객의 주문이 지금 어떤 상태야? 환불 안내에 참고하려고.")
