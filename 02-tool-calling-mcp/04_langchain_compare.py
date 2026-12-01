"""
04. 같은 일을 LangChain 으로 — 01_tool_loop.py (직접 구현) 와 비교

배우는 것
- LangChain 은 LLM 이 아니다. **LLM 을 부르는 코드를 편하게 해 주는 라이브러리**다. (Spring 의 JdbcTemplate 같은 것)
  - 모델(qwen2.5) = 답을 만드는 것 / Ollama = 모델을 띄우는 서버 / LangChain = 우리 앱 쪽 코드
- 01 에서 직접 짠 것 (툴 JSON 스키마, 이름→함수 매핑, tool_calls 루프, 에러 처리) 을 LangChain 이 대신 해 준다.
- LLM 은 똑같이 Ollama 의 OpenAI 호환 API 를 쓴다 → 운영에서 vLLM 으로 바꾸는 방법도 똑같이 base_url.

01 과 나란히 비교:
    python 02-tool-calling-mcp/01_tool_loop.py "김민수 고객 주문 배송 상태 알려줘"
    python 02-tool-calling-mcp/04_langchain_compare.py "김민수 고객 주문 배송 상태 알려줘"
"""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.tools import ToolException
from langchain_openai import ChatOpenAI

# 샘플 데이터는 MCP 서버 프로젝트(support-mcp-server/)에 있다. 같은 함수를 툴로 쓴다.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support-mcp-server"))
import support_data  # noqa: E402

load_dotenv()

# 폐쇄망 주의: LangChain 은 LANGSMITH_TRACING=true 면 실행 기록을 외부 서비스(LangSmith)로 보낸다. 기본은 꺼짐.
assert os.getenv("LANGSMITH_TRACING", "false").lower() != "true", "자체 LLM 환경에서는 외부 트레이싱을 끈다"

# ── 1. 모델 연결: 01 의 OpenAI(base_url=...) 와 같은 것 ─────────────────
model = ChatOpenAI(
    base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama",
    model=os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b"),
)


def _find(fn, *args):
    """'없음' 을 ToolException 으로 바꾼다. 기본 설정의 LangChain 은 툴 예외가 나면 **앱 전체가 죽는다**.
    (01 에서는 run_tool 의 try/except 로 직접 처리했다 → 프레임워크를 써도 에러 설계는 내 몫)"""
    try:
        return fn(*args)
    except LookupError as e:
        raise ToolException(str(e)) from e


# ── 2. 툴: 01 에서는 JSON 스키마를 손으로 썼다. 여기선 @tool 이 타입 힌트 + docstring 으로 만든다 ──
@tool
def get_ticket(ticket_id: int) -> dict:
    """고객 문의 1건을 ID 로 조회한다. 문의 내용, 고객 이름, 상태를 돌려준다."""
    return _find(support_data.get_ticket, ticket_id)


@tool
def get_customer_orders(customer_name: str) -> list[dict]:
    """고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문/배송/환불 문의에 사용."""
    return support_data.get_customer_orders(customer_name)


@tool
def get_order_status(order_id: int) -> dict:
    """주문번호로 주문 1건의 배송 상태를 조회한다."""
    return _find(support_data.get_order_status, order_id)


# ToolException 을 LLM 에게 "에러 결과" 로 돌려주게 한다 (안 하면 예외가 그대로 터짐)
for t in (get_ticket, get_order_status):
    t.handle_tool_error = True

SYSTEM = (
    "너는 고객지원 상담원을 돕는 어시스턴트다. 문의와 주문 정보는 반드시 툴로 조회해서 답한다. "
    "툴 결과에 없는 내용은 지어내지 말고 '확인 필요' 라고 쓴다. 짧은 한국어로 답한다."
)

# ── 3. 루프: 01 의 for turn ... tool_calls ... role=tool 반복을 create_agent 가 대신 한다 ──
agent = create_agent(model, tools=[get_ticket, get_customer_orders, get_order_status], system_prompt=SYSTEM)


def main(question: str) -> None:
    print(f"질문: {question}\n")
    started = time.perf_counter()
    # recursion_limit = 01 의 MAX_TURNS 같은 안전장치
    result = agent.invoke({"messages": [{"role": "user", "content": question}]}, {"recursion_limit": 10})
    elapsed = time.perf_counter() - started

    # 중간 과정은 messages 에 다 남아 있다 (01 에서 print 로 찍던 것)
    for m in result["messages"]:
        for call in getattr(m, "tool_calls", None) or []:
            print(f"  → 툴 실행: {call['name']}({call['args']})")
        if m.type == "tool":
            print(f"    결과: {m.content[:120]}{'...' if len(m.content) > 120 else ''}")

    print(f"\n답변 ({elapsed:.1f}s):\n{result['messages'][-1].content}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "김민수 고객 주문 배송 상태 알려줘")
