"""Step03 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 ClassificationParserTest 와 같은 5개)"""

import pytest

from step03.classification_parser import Category, InvalidResultError, Urgency, parse


def test_정상_JSON():
    r = parse('{"category":"REFUND","urgency":"HIGH","reason":" 10일째 미수령 "}')
    assert r.category == Category.REFUND
    assert r.urgency == Urgency.HIGH
    assert r.reason == "10일째 미수령"


def test_코드블록으로_감싼_JSON_과_소문자():
    r = parse('```json\n{"category":"account","urgency":"low","reason":"로그인 불가"}\n```')
    assert r.category == Category.ACCOUNT
    assert r.urgency == Urgency.LOW


def test_한국어_값():
    assert parse('{"category":"배송 문의","urgency":"긴급","reason":"r"}').category == Category.DELIVERY
    assert parse('{"category":"로그인","urgency":"높음","reason":"r"}').urgency == Urgency.HIGH


def test_모르는_값은_OTHER_와_NORMAL():
    r = parse('{"category":"칭찬","urgency":"???","reason":"r"}')
    assert r.category == Category.OTHER
    assert r.urgency == Urgency.NORMAL
    assert parse('{"reason":"필드가 빠짐"}').category == Category.OTHER


def test_쓸_수_없는_결과는_예외():
    for text in ["분류: 환불", '{"category":"REFUND","urgency":"HIGH"}', '{"category":"REFUND","reason":"   "}', None]:
        with pytest.raises(InvalidResultError):
            parse(text)
