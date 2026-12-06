"""
02. 에이전트 — 순서를 **LLM 이** 정한다 (Agentic RAG = 검색도 툴)

배우는 것
- LLM 에게 툴 6개(MCP 문의·주문 4개 + search_docs + save_draft)를 주고 "초안 만들어 저장해" 만 시킨다.
  무엇을 어떤 순서로 몇 번 부를지는 LLM 이 정한다.
- 안전장치는 **코드에**: LLM 호출 최대 6번, 툴 호출 최대 8번, 권한은 코드가 정함(LLM 인자 아님), 모든 호출 기록.
- 같은 문의를 01_workflow.py 와 비교: LLM 호출 수, 시간, 결과 품질, 예측 가능성.

준비: python 04-rag/02_ingest.py, Ollama qwen2.5:7b + bge-m3
실행: python 05-agent/02_agent.py [문의 ID]
"""

import asyncio
import sys

from agent_kit import Toolbox, mcp_client, open_db, run_agent


async def main(ticket_id: int) -> None:
    task = f"{ticket_id}번 문의를 확인하고, 필요하면 고객 주문과 규정을 조회해서 답변 초안을 만든 뒤 save_draft 로 저장해 줘."
    print(f"■ 에이전트 — 작업: {task}\n")
    async with mcp_client() as mcp:
        with open_db() as conn:
            toolbox = Toolbox(mcp, conn, roles=["agent"])  # 권한은 여기서 코드가 고정
            r = await run_agent(task, toolbox, max_llm_calls=6, max_tool_calls=8)

    tools_used = [s.name for s in r.steps if s.kind != "llm"]
    print(f"\n  종료 이유: {r.stopped_by}")
    print(f"  LLM 호출 {r.llm_calls}번, 툴 호출 {r.tool_calls}번, 형식 오류 {r.malformed}번, 전체 {r.elapsed:.1f}s")
    print(f"  툴 순서: {' → '.join(tools_used) or '(없음)'}")
    print("  최종 보고: " + r.answer.replace("\n", "\n            "))
    draft = r.drafts.get(ticket_id)
    print("  저장된 초안: " + (draft.replace("\n", "\n            ") if draft else "(저장 안 함)"))
    for s in r.sources:
        print(f"  출처(검색한 문서): {s}")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1))
