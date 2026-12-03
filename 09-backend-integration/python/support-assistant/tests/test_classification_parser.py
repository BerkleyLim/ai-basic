"""step03: LLM 분류 JSON 검증. LLM 없이 실제로 나올 법한 출력으로 테스트한다 (Spring ClassificationParserTest 와 같은 내용).

실행: python -m pytest tests/test_classification_parser.py
"""

import pytest

from app.assistant.classify.models import TicketCategory, Urgency
from app.assistant.classify.parser import parse
from app.common.errors import AiResponseError


def test_정상_JSON():
    r = parse('{"category":"REFUND","urgency":"HIGH","reason":"10일째 미수령, 환불 요청"}')
    assert r.category == TicketCategory.REFUND
    assert r.urgency == Urgency.HIGH
    assert r.reason == "10일째 미수령, 환불 요청"


def test_코드블록으로_감싼_JSON():
    r = parse('```json\n{"category":"account","urgency":"normal","reason":"로그인 불가"}\n```')
    assert r.category == TicketCategory.ACCOUNT
    assert r.urgency == Urgency.NORMAL


def test_한국어_값과_모르는_값():
    assert parse('{"category":"배송 문의","urgency":"긴급","reason":"r"}').category == TicketCategory.DELIVERY
    assert parse('{"category":"칭찬","urgency":"?","reason":"r"}').category == TicketCategory.OTHER
    assert parse('{"category":"칭찬","urgency":"?","reason":"r"}').urgency == Urgency.NORMAL


@pytest.mark.parametrize("text", ["분류: 환불", '{"category":"REFUND","urgency":"HIGH"}', "  ", '["REFUND"]'])
def test_깨진_JSON과_근거_없음은_422(text):
    with pytest.raises(AiResponseError):
        parse(text)
