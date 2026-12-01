"""실습 5: MCP 서버를 처음부터 만들어서 Claude Code 에 직접 붙이기

ex02 는 같은 프로세스 안에서 점검만 했다. 이번엔 **진짜 서버 파일**을 만든다:
  - 다른 프로그램(Claude Code, 02_mcp_client.py)이 이 파일을 실행해서 붙는다 (stdio)
  - --http 로 띄우면 포트에서 기다린다 (Streamable HTTP)

주제: "FAQ 조회" 서버 (문의·주문 서버와 별개인 두 번째 MCP 서버)
  - 상담원이 "환불 규정 뭐였지?" 를 물으면 LLM 이 search_faq 툴로 찾는다

할 일: TODO 를 채운다.
막히면: ../mcp_server/server.py (정답 구조가 같다)

확인 1 (LLM 없이, stdio):
    python 02-tool-calling-mcp/practice/ex05_my_mcp_server.py --check
확인 2 (HTTP):
    python 02-tool-calling-mcp/practice/ex05_my_mcp_server.py --http      # 터미널 1, :8766
    → 02_mcp_client.py 의 URL 을 8766 으로 바꿔 접속해 보기               # 터미널 2
확인 3 (Claude Code 에 붙이기): 저장소 루트의 .mcp.json 에 아래를 추가하고 claude 재시작 → 승인 → /mcp
    "faq": {
      "command": "${HOME}/miniconda3/envs/ai-basic/bin/python",
      "args": ["02-tool-calling-mcp/practice/ex05_my_mcp_server.py"]
    }
    → "faq MCP 로 환불 규정 찾아줘"
"""

import argparse
import asyncio
import logging
import sys

from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

# 규칙: stdio 서버는 stdout 에 아무것도 찍으면 안 된다 → 로그는 stderr
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="[faq-mcp] %(message)s")
log = logging.getLogger(__name__)

FAQS = [
    {"id": 1, "category": "환불", "question": "환불은 언제까지 되나요?",
     "answer": "상품 수령 후 7일 이내 환불 신청이 가능합니다. 단순 변심은 왕복 배송비가 부과됩니다."},
    {"id": 2, "category": "배송", "question": "배송은 얼마나 걸리나요?",
     "answer": "결제 후 영업일 기준 2~3일 걸립니다. 물류센터 사정으로 지연되면 문자로 안내합니다."},
    {"id": 3, "category": "계정", "question": "비밀번호를 잊어버렸어요.",
     "answer": "로그인 화면의 '비밀번호 찾기' 로 재설정합니다. 상담원은 고객의 비밀번호를 묻지 않습니다."},
    {"id": 4, "category": "주문", "question": "단체 주문 할인이 있나요?",
     "answer": "30개 이상 주문 시 담당자가 견적을 따로 안내합니다."},
]

# TODO 1: 이름이 "faq" 인 MCPServer 만들기. instructions 에 "FAQ 조회 전용, 수정 불가" 같은 설명
server = None


# TODO 2: @server.tool() 붙이기
def search_faq(keyword: str) -> list[dict]:
    # TODO 3: docstring = 툴 설명. 무엇을 입력받아 무엇을 돌려주는지, 언제 쓰는지
    log.info("search_faq keyword=%s", keyword)
    # TODO 4: keyword 가 category, question, answer 중 하나에 들어 있는 FAQ 만 골라서 반환
    return []


# TODO 5: 툴 하나 더 만들기 — get_faq(faq_id: int) -> dict
#   - FAQ 1건 조회, 없으면 ToolError("FAQ {id} 를 찾을 수 없습니다") 를 던진다
#   - docstring 도 쓴다


# TODO 6 (선택): list_categories() -> list[str]  카테고리 목록 (중복 없이)


# ── 실행부 (수정하지 않아도 됨) ──────────────────────────────────────
async def check() -> None:
    """--check: 이 파일을 자식 프로세스(stdio)로 실행해서, 다른 프로그램처럼 붙어 본다."""
    from mcp import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=[__file__])
    async with Client(params) as client:
        names = [t.name for t in (await client.list_tools()).tools]
        print(("✅" if "search_faq" in names else "❌"), "툴 목록:", names)

        r = await client.call_tool("search_faq", {"keyword": "환불"})
        text = "".join(c.text for c in r.content if c.type == "text")
        print(("✅" if not r.is_error and "7일" in text else "❌"), "search_faq('환불') 에 7일 규정이 나온다")

        if "get_faq" in names:
            r = await client.call_tool("get_faq", {"faq_id": 99})
            text = "".join(c.text for c in r.content if c.type == "text")
            print(("✅" if r.is_error and "찾을 수 없습니다" in text else "❌"), "get_faq(99) 는 is_error + 이유:", text)
        else:
            print("❌ get_faq 툴이 없다 (TODO 5)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="자식 프로세스로 띄워서 점검")
    parser.add_argument("--http", action="store_true", help="Streamable HTTP 로 실행")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()

    if args.check:
        asyncio.run(check())
    elif args.http:
        server.run("streamable-http", host="127.0.0.1", port=args.port)
    else:
        server.run()  # stdio


if __name__ == "__main__":
    main()

# 도전 1: 이 FAQ 서버와 문의·주문 서버(mcp_server)를 둘 다 .mcp.json 에 붙이고
#         "1번 문의에 답할 때 참고할 FAQ 찾아줘" 를 Claude Code 에 물어보기 → 서버 두 개의 툴을 섞어 쓰는지
# 도전 2: search_faq 를 키워드 포함 대신 임베딩 유사도로 바꾸면? → 03 단계(임베딩)로 이어진다
