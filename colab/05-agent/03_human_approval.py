"""
03. 사람 승인 — 위험한 툴은 LLM 이 요청해도 **사람이 승인해야** 실행된다

배우는 것
- issue_refund(환불 실행) 는 돈이 나가는 툴이다. LLM 은 **요청만** 하고, 실행 여부는 코드의 approver 가 정한다.
- approver 는 화면의 "승인 / 거절" 버튼이라고 생각하면 된다 (여기서는 명령행 옵션으로 흉내).
- 거절되면 LLM 에게 "승인 거절" 결과를 돌려주고, LLM 은 그걸 보고 보고서를 쓴다. 돈은 안 나간다.
- 승인 요청 내용(어떤 주문, 어떤 사유)을 **기록**으로 남긴다 → 감사(audit) 로그.

실행:
    python 05-agent/03_human_approval.py            # 기본: 상담원이 거절
    python 05-agent/03_human_approval.py --approve  # 상담원이 승인
"""

import asyncio
import json
import sys
from datetime import datetime

from agent_kit import Toolbox, mcp_client, open_db, run_agent

APPROVE = "--approve" in sys.argv
AUDIT_LOG: list[dict] = []


def approver(tool_name: str, args: dict) -> bool:
    """사람 승인 단계. 실제로는 상담원 화면에 '환불 승인 요청' 을 띄우고 버튼 입력을 기다린다."""
    decision = APPROVE
    AUDIT_LOG.append({"at": datetime.now().isoformat(timespec="seconds"), "tool": tool_name, "args": args,
                      "decision": "승인" if decision else "거절", "by": "상담원(시뮬레이션)"})
    print(f"    🙋 승인 요청: {tool_name}({json.dumps(args, ensure_ascii=False)}) → {'승인' if decision else '거절'}")
    return decision


async def main() -> None:
    task = ("김민수 고객이 주문 1002(충전 케이블) 환불을 원한다. 사유는 단순 변심이다. "
            "규정을 확인한 뒤, 환불이 필요하면 issue_refund 툴로 환불을 요청하고 결과를 보고해 줘.")
    print(f"■ 작업: {task}")
    print(f"■ 상담원 결정(시뮬레이션): {'승인' if APPROVE else '거절'}\n")

    async with mcp_client() as mcp:
        with open_db() as conn:
            toolbox = Toolbox(mcp, conn, roles=["agent"], approver=approver, allow_refund=True)
            r = await run_agent(task, toolbox, max_llm_calls=6, max_tool_calls=6)

    print(f"\n  LLM {r.llm_calls}번, 툴 {r.tool_calls}번, 형식 오류 {r.malformed}번, {r.elapsed:.1f}s, 종료={r.stopped_by}")
    print(f"  툴 순서: {' → '.join(s.name + ('(⛔)' if s.kind == 'blocked' else '') for s in r.steps if s.kind != 'llm')}")
    print("  최종 보고: " + r.answer.replace("\n", "\n            "))
    print(f"  감사 로그: {json.dumps(AUDIT_LOG, ensure_ascii=False) if AUDIT_LOG else '(환불 요청 없음 — LLM 이 issue_refund 를 부르지 않음)'}")


if __name__ == "__main__":
    asyncio.run(main())
