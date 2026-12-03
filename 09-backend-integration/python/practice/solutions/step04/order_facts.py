"""[정답] Step04 실습: 업무 규칙은 LLM 이 아니라 코드로 — 주문 → "사실" 문장

배경: 05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
      그래서 경과일과 규정 적용은 코드가 계산하고, LLM 에는 결과 문장만 넘긴다.
규정: 결제 후 7일 넘게 미출고 → 배송비 없이 취소 / 단순 변심 환불 = 수령 후 7일 이내 / 하자 환불 = 수령 후 30일 이내

할 일: TODO 를 채워서 tests/test_step04_order_facts.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step04_order_facts.py
완성본: python/support-assistant/app/assistant/order/facts.py
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Status(StrEnum):
    PREPARING = "PREPARING"
    DELAYED = "DELAYED"
    SHIPPING = "SHIPPING"
    DELIVERED = "DELIVERED"


@dataclass(frozen=True)
class Order:
    id: int
    status: Status
    ordered_at: date
    delivered_at: date | None = None


def fact(o: Order, today: date) -> str:
    """결과 문장에 반드시 들어가야 하는 핵심 문구는 테스트를 보고 맞춘다."""
    since_order = (today - o.ordered_at).days
    match o.status:
        case Status.PREPARING | Status.DELAYED:
            if since_order > 7:
                return f"주문 {o.id}: 결제 후 {since_order}일째 미출고 → 배송비 없이 주문 취소 가능"
            return f"주문 {o.id}: 결제 후 {since_order}일째 미출고 → {7 - since_order}일 남음"
        case Status.SHIPPING:
            return f"주문 {o.id}: 배송 중 → 송장 조회 안내"
        case Status.DELIVERED:
            since_delivery = (today - o.delivered_at).days
            if since_delivery <= 7:
                return f"주문 {o.id}: 수령 {since_delivery}일째 → 단순 변심 환불 가능"
            if since_delivery <= 30:
                return f"주문 {o.id}: 수령 {since_delivery}일째 → 하자면 30일 이내라 환불 가능"
            return f"주문 {o.id}: 수령 {since_delivery}일째 → 하자 환불 기간(30일)도 지남"
    raise ValueError(f"알 수 없는 상태: {o.status}")   # Java switch 식과 달리 match 는 빠진 case 를 안 잡아 준다
