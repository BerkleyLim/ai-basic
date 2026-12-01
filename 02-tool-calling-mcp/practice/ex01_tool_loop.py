"""실습 1: Tool Calling 루프 직접 만들기 (자체 LLM)

할 일: TODO 를 채워서 "주문 1001 상태는?" 에 LLM 이 툴을 불러 답하게 만든다.
막히면: ../01_tool_loop.py 참고 (정답 코드)
준비: Ollama 실행 (brew services start ollama), qwen2.5:7b
실행: python 02-tool-calling-mcp/practice/ex01_tool_loop.py
"""

import json
import os
import sys
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import support_data  # noqa: E402  (샘플 문의·주문 데이터와 조회 함수)

client = OpenAI(base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"), api_key="ollama")
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")

# TODO 1: get_order_status 툴 정의 (OpenAI 호환 형식)
#   - name: "get_order_status"
#   - description: LLM 이 "언제" 이 툴을 쓸지 알 수 있게 한 문장으로
#   - parameters: order_id (integer) 하나, 필수
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "TODO",
            "description": "TODO",
            "parameters": {},
        },
    },
]

# TODO 2: 툴 이름 → 실제 함수 연결 (support_data.get_order_status)
HANDLERS = {}


def run_tool(name: str, arguments_json: str) -> str:
    """툴을 실행해서 결과를 JSON 문자열로. 없는 주문이면 에러도 LLM 에 돌려준다."""
    args = json.loads(arguments_json or "{}")
    try:
        # TODO 3: HANDLERS 에서 함수를 찾아 **args 로 호출하고 json.dumps(..., ensure_ascii=False) 로 반환
        raise NotImplementedError
    except LookupError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


messages = [
    {"role": "system", "content": "고객지원 어시스턴트. 주문 정보는 반드시 툴로 조회한다. 짧은 한국어로 답한다."},
    {"role": "user", "content": "주문 1001 상태는?"},
]

for turn in range(5):  # 무한 루프 방지
    response = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
    message = response.choices[0].message
    print(f"[{turn + 1}회차] finish_reason={response.choices[0].finish_reason}")

    # TODO 4: tool_calls 가 없으면 최종 답변(message.content)을 출력하고 break


    # TODO 5: LLM 의 요청 메시지를 그대로 대화에 추가
    #   힌트: messages.append(message.model_dump(exclude_none=True))


    # TODO 6: message.tool_calls 를 돌면서 run_tool 로 실행하고
    #   {"role": "tool", "tool_call_id": call.id, "content": 결과} 를 messages 에 추가


# 도전 1: "주문 9999 상태는?" 으로 바꿔서 에러가 LLM 에게 어떻게 전달되는지 확인
# 도전 2: TODO 3 의 try/except 를 지우면 어떻게 되나? (→ 04_langchain_compare.py 의 관찰 4 와 비교)
