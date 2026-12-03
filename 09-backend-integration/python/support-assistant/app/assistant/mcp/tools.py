"""이 앱의 조회 기능을 MCP 툴로 노출 (step05, Spring 의 SupportMcpTools). Claude Code · Codex · 다른 앱의 LLM 이 붙어서 쓴다.

02 단계에서는 **별도 MCP 서버**(02-tool-calling-mcp/mcp_server/server.py)를 만들었다.
여기서는 **기존 백엔드가 자기 기능을 툴로 내놓는** 실무 패턴:
  - 툴은 기존 서비스(TicketService, OrderService)를 그대로 호출한다 (로직 중복 없음, 연결 관리도 그대로)
  - **조회만** 노출한다. 답변 등록·환불 같은 쓰기 툴은 없다 (LLM 이 잘못 골라도 데이터가 안 바뀌게 — 05 Agent)
  - 툴 설명(docstring = description)은 API 문서이자 프롬프트 (02 실습 ex04: 설명이 선택을 바꾼다)

툴 이름·설명·인자 이름(ticketId, customerName, orderId)은 Spring 판과 같다 → 클라이언트는 어느 언어 서버에 붙어도 같은 툴을 본다.
인자 이름이 Python 관례(snake_case)가 아니라 camelCase 인 이유가 이것이다 (입력 스키마 = 파라미터 이름).

없는 데이터는 ToolError 로 던진다 → 클라이언트에 is_error=True + 이유가 간다.
그냥 예외(NotFoundError 그대로)는 SDK 가 메시지를 숨긴다 (내부 정보 유출 방지, 02 단계에서 확인).

sync def 툴이라도 괜찮다: SDK 가 anyio.to_thread.run_sync 로 스레드 풀에서 부른다 (FastAPI 의 def 핸들러와 같은 그림).
"""

import logging
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from app.common.errors import NotFoundError
from app.dependencies import get_order_service, get_ticket_service
from app.order.models import OrderResponse
from app.ticket.models import TicketResponse, TicketStatus

log = logging.getLogger(__name__)

mcp_server = MCPServer(
    name="support-python",
    instructions="고객지원 문의와 주문을 조회하는 툴. 조회만 가능하고 수정은 할 수 없다.",
)


class OpenTicket(BaseModel):
    """목록용 요약 (내용은 빼서 LLM 입력을 줄인다)"""
    id: int
    customerName: str
    title: str


@mcp_server.tool(name="get_ticket",
                 description="고객 문의 1건을 ID 로 조회한다. 문의 제목, 내용, 고객 이름, 처리 상태를 돌려준다.")
def get_ticket(ticketId: Annotated[int, Field(description="문의 ID")]) -> TicketResponse:  # noqa: N803 (Spring 과 같은 인자 이름)
    log.info("mcp tool=get_ticket ticketId=%s", ticketId)
    try:
        return get_ticket_service().get(ticketId)
    except NotFoundError as e:
        raise ToolError(str(e)) from e   # "문의를 찾을 수 없습니다. id=999" 가 그대로 클라이언트에


@mcp_server.tool(name="list_open_tickets",
                 description="아직 처리되지 않은(OPEN) 문의 목록을 조회한다. 문의 ID, 고객 이름, 제목만 돌려준다.")
def list_open_tickets() -> list[OpenTicket]:
    log.info("mcp tool=list_open_tickets")
    return [OpenTicket(id=t.id, customerName=t.customerName, title=t.title)
            for t in get_ticket_service().find_all() if t.status == TicketStatus.OPEN]


@mcp_server.tool(name="get_customer_orders",
                 description="고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문·배송·환불 문의에 사용.")
def get_customer_orders(
    customerName: Annotated[str, Field(description="고객 이름 (예: 김민수)")],  # noqa: N803
) -> list[OrderResponse]:
    log.info("mcp tool=get_customer_orders customerName=%s", customerName)
    return get_order_service().find_by_customer(customerName)


@mcp_server.tool(name="get_order_status",
                 description="주문번호로 주문 1건의 상품, 수량, 배송 상태, 주문일, 배송완료일을 조회한다.")
def get_order_status(orderId: Annotated[int, Field(description="주문번호 (예: 1001)")]) -> OrderResponse:  # noqa: N803
    log.info("mcp tool=get_order_status orderId=%s", orderId)
    order = get_order_service().find_by_id(orderId)
    if order is None:
        raise ToolError(f"주문 {orderId} 를 찾을 수 없습니다")
    return order
