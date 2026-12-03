"""step04: 업무 규칙(경과일·취소·환불 가능)은 코드가 계산한다. 오늘 날짜를 고정해서 검증 (Spring OrderFactsTest 와 같은 4개).

실행: python -m pytest tests/test_order_facts.py
"""

from datetime import date

from app.assistant.order.facts import fact, order_facts
from app.order.models import OrderResponse, OrderStatus

TODAY = date(2026, 12, 3)


def order(order_id: int, status: OrderStatus, ordered_at: date, delivered_at: date | None = None) -> OrderResponse:
    return OrderResponse(orderId=order_id, customerName="김민수", item="무선 이어폰", quantity=1, status=status,
                         orderedAt=ordered_at, deliveredAt=delivered_at, carrierNote=None)


def test_결제_후_7일_넘게_미출고면_무료_취소_가능():
    f = fact(order(1001, OrderStatus.DELAYED, date(2026, 11, 21)), TODAY)
    assert "12일째 미출고" in f and "배송비 없이 주문 취소 가능" in f


def test_아직_7일_안됐으면_남은_날짜():
    f = fact(order(1, OrderStatus.PREPARING, date(2026, 11, 30)), TODAY)
    assert "3일째 미출고" in f and "4일 남음" in f


def test_수령_후_기간별_환불_규정():
    f = fact(order(1, OrderStatus.DELIVERED, date(2026, 11, 25), date(2026, 11, 28)), TODAY)
    assert "수령 5일째" in f and "단순 변심 환불 가능" in f
    f = fact(order(1, OrderStatus.DELIVERED, date(2026, 11, 10), date(2026, 11, 13)), TODAY)
    assert "수령 20일째" in f and "하자면 30일 이내라 환불 가능" in f
    # 05 Agent 에서 LLM 이 "7일 이내" 라고 우겼던 주문 1002 (10/4 배송완료 → 60일)
    f = fact(order(1002, OrderStatus.DELIVERED, date(2026, 10, 2), date(2026, 10, 4)), TODAY)
    assert "수령 60일째" in f and "하자 환불 기간(30일)도 지남" in f


def test_여러_주문():
    facts = order_facts([order(1001, OrderStatus.DELAYED, date(2026, 11, 21)),
                         order(1003, OrderStatus.SHIPPING, date(2026, 11, 29))], TODAY)
    assert len(facts) == 2
    assert "배송 중" in facts[1] and "송장 조회" in facts[1]


def test_문장이_Spring_판과_글자까지_같다():
    # 세 언어가 같은 주문이면 같은 사실을 LLM 에 넘긴다 (Spring step04 문서의 실측 문장)
    assert fact(order(1001, OrderStatus.DELAYED, date(2026, 11, 21)), TODAY) == \
        "주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**"
