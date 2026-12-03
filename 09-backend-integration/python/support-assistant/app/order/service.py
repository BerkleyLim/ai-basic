"""기존 주문 시스템의 조회 API 역할 (step04, Spring 의 OrderService). AI 쪽은 이 서비스로 **읽기만** 한다.

@Transactional(readOnly = true) 자리: 연결을 열고 SELECT 하나 → 바로 닫는다 (쓰기 메서드 없음).
실무에서는 이 자리에 기존 주문 API 호출이나 DB 뷰가 온다.
"""

from app.common.db import Database
from app.order import repository
from app.order.models import OrderResponse


class OrderService:
    def __init__(self, db: Database):
        self._db = db

    def find_by_customer(self, customer_name: str) -> list[OrderResponse]:
        with self._db.connection() as conn:
            return [OrderResponse.from_row(r) for r in repository.find_by_customer(conn, customer_name)]

    def find_by_id(self, order_id: int) -> OrderResponse | None:
        """step05: 주문번호로 1건 (MCP 툴 get_order_status). 없으면 None (Spring 은 Optional)."""
        with self._db.connection() as conn:
            row = repository.find_by_id(conn, order_id)
        return OrderResponse.from_row(row) if row else None
