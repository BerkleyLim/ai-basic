"""step05: MCP 툴 (DB 없이). mcp.Client 에 서버 객체를 넘기면 **프로세스 안(in-memory)** 으로 붙는다 → HTTP 없이 툴 계약만 검증.
서비스는 monkeypatch 로 가짜를 끼운다 (툴 모듈이 get_xxx_service() 를 부르는 자리).

실행: python -m pytest tests/test_mcp_tools.py
"""

import asyncio
from datetime import date, datetime

import pytest
from mcp import Client

from app.assistant.mcp import tools
from app.common.errors import NotFoundError
from app.order.models import OrderResponse, OrderStatus
from app.ticket.models import TicketResponse

TICKET = TicketResponse(id=3, customerName="박준호", title="단체 주문", content="50개 할인?", status="OPEN",
                        answer=None, createdAt=datetime(2026, 12, 1))
ORDER = OrderResponse(orderId=1001, customerName="김민수", item="무선 이어폰", quantity=1, status=OrderStatus.DELAYED,
                      orderedAt=date(2026, 11, 21), deliveredAt=None, carrierNote="물류센터 출고 지연")


class FakeTickets:
    def get(self, ticket_id):
        if ticket_id != 3:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TICKET

    def find_all(self):
        return [TICKET, TICKET.model_copy(update={"id": 4, "status": "ANSWERED"})]


class FakeOrders:
    def find_by_customer(self, name):
        return [ORDER] if name == "김민수" else []

    def find_by_id(self, order_id):
        return ORDER if order_id == 1001 else None


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    monkeypatch.setattr(tools, "get_ticket_service", lambda: FakeTickets())
    monkeypatch.setattr(tools, "get_order_service", lambda: FakeOrders())


def call(name: str, args: dict | None = None):
    async def run():
        async with Client(tools.mcp_server) as c:
            return await c.call_tool(name, args or {})
    return asyncio.run(run())


def test_툴_4개_이름과_인자_이름이_Spring_과_같다():
    async def run():
        async with Client(tools.mcp_server) as c:
            return (await c.list_tools()).tools
    by_name = {t.name: t for t in asyncio.run(run())}
    assert set(by_name) == {"get_ticket", "list_open_tickets", "get_customer_orders", "get_order_status"}
    assert list(by_name["get_ticket"].input_schema["properties"]) == ["ticketId"]
    assert list(by_name["get_customer_orders"].input_schema["properties"]) == ["customerName"]
    assert by_name["get_order_status"].input_schema["properties"]["orderId"]["description"] == "주문번호 (예: 1001)"


def test_조회_성공():
    r = call("get_ticket", {"ticketId": 3})
    assert not r.is_error and r.structured_content["customerName"] == "박준호"
    r = call("list_open_tickets")
    assert r.structured_content["result"] == [{"id": 3, "customerName": "박준호", "title": "단체 주문"}]   # OPEN 만
    r = call("get_order_status", {"orderId": 1001})
    assert r.structured_content["status"] == "DELAYED"


def test_없는_데이터는_is_error_와_이유():
    r = call("get_ticket", {"ticketId": 999})
    assert r.is_error and "문의를 찾을 수 없습니다. id=999" in r.content[0].text
    r = call("get_order_status", {"orderId": 9999})
    assert r.is_error and "주문 9999 를 찾을 수 없습니다" in r.content[0].text
