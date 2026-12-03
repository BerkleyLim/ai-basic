"""분류 값과 응답 DTO (step03, Spring 의 TicketCategory / Urgency / ClassificationDto)."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class TicketCategory(StrEnum):
    """LLM 은 이 값 중 하나만 고를 수 있다 (JSON 스키마 enum)."""
    REFUND = "REFUND"       # 환불·반품
    DELIVERY = "DELIVERY"   # 배송
    ACCOUNT = "ACCOUNT"     # 계정·로그인
    ORDER = "ORDER"         # 주문·단체 주문
    PAYMENT = "PAYMENT"     # 결제·영수증
    OTHER = "OTHER"         # 기타 / 모르겠음


class Urgency(StrEnum):
    """HIGH = 오늘 처리해야 함 (돈·로그인 불가·장기 지연)"""
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


class ClassificationResponse(BaseModel):
    ticketId: int
    category: TicketCategory
    urgency: Urgency
    reason: str
    model: str
    classifiedAt: datetime

    @classmethod
    def from_row(cls, row: dict) -> "ClassificationResponse":
        return cls(ticketId=row["ticket_id"], category=row["category"], urgency=row["urgency"],
                   reason=row["reason"], model=row["model"], classifiedAt=row["classified_at"])
