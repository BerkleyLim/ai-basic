"""Step04 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 OrderFactsTest 와 같은 5개)"""

from datetime import date

from step04.order_facts import Order, Status, fact

TODAY = date(2026, 12, 3)


def test_결제_후_7일_넘게_미출고면_무료_취소():
    f = fact(Order(1001, Status.DELAYED, date(2026, 11, 21)), TODAY)
    assert "12일째 미출고" in f
    assert "배송비 없이 주문 취소 가능" in f


def test_딱_7일이면_아직_아님():
    f = fact(Order(1, Status.PREPARING, date(2026, 11, 26)), TODAY)
    assert "7일째 미출고" in f
    assert "0일 남음" in f
    assert "취소 가능" not in f


def test_배송_중():
    f = fact(Order(1003, Status.SHIPPING, date(2026, 11, 29)), TODAY)
    assert "배송 중" in f
    assert "송장 조회" in f


def test_수령_후_기간별_환불():
    f = fact(Order(1, Status.DELIVERED, date(2026, 11, 20), date(2026, 11, 26)), TODAY)
    assert "수령 7일째" in f and "단순 변심 환불 가능" in f
    f = fact(Order(1, Status.DELIVERED, date(2026, 11, 1), date(2026, 11, 3)), TODAY)
    assert "수령 30일째" in f and "하자면 30일 이내라 환불 가능" in f


def test_LLM_이_7일_이내라고_우겼던_주문_1002():
    f = fact(Order(1002, Status.DELIVERED, date(2026, 10, 2), date(2026, 10, 4)), TODAY)
    assert "수령 60일째" in f
    assert "하자 환불 기간(30일)도 지남" in f
