"""주문 DTO (step04, Spring 의 OrderStatus + OrderDto).

**기존 주문 시스템**을 흉내 낸 조회 전용 샘플 — AI 쪽은 읽기만 한다.
필드 이름은 Spring OrderDto 와 같은 camelCase (MCP 툴 결과 JSON 도 세 언어가 같게).
"""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel


class OrderStatus(StrEnum):
    PREPARING = "PREPARING"   # 출고 전
    DELAYED = "DELAYED"       # 배송 지연 (출고 지연)
    SHIPPING = "SHIPPING"     # 배송 중
    DELIVERED = "DELIVERED"   # 배송 완료


class OrderResponse(BaseModel):
    orderId: int              # 주문번호 (1001 ...) — 기존 시스템의 번호를 그대로
    customerName: str
    item: str
    quantity: int
    status: OrderStatus
    orderedAt: date
    deliveredAt: date | None  # 배송완료일 (배송 전이면 None)
    carrierNote: str | None

    @classmethod
    def from_row(cls, row: dict) -> "OrderResponse":
        return cls(
            orderId=row["id"], customerName=row["customer_name"], item=row["item"], quantity=row["quantity"],
            status=row["status"], orderedAt=row["ordered_at"], deliveredAt=row["delivered_at"],
            carrierNote=row["carrier_note"],
        )
