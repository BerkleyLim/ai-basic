"""Step03 실습: LLM 이 돌려준 분류 JSON 을 검증된 결과로 바꾸기

무엇을 배우나: "스키마로 묶어도 백엔드가 다시 검증한다" — 관대하게 받고(매핑·OTHER), 쓸 수 없으면 예외(→ 422)

작은 자체 LLM 은 JSON 스키마를 줘도 이런 걸 섞어 보낸다:
    ```json ... ```  코드 블록 / "refund" 소문자 / "배송 문의" 한국어 / 목록에 없는 값 / reason 누락 / JSON 아님

할 일: TODO 를 채워서 tests/test_step03_classification_parser.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step03_classification_parser.py
막히면: solutions/step03/classification_parser.py
완성본: python/support-assistant/app/assistant/classify/parser.py
"""

import json  # noqa: F401  (TODO 2 에서 사용)
from dataclasses import dataclass
from enum import StrEnum


class Category(StrEnum):
    REFUND = "REFUND"
    DELIVERY = "DELIVERY"
    ACCOUNT = "ACCOUNT"
    ORDER = "ORDER"
    PAYMENT = "PAYMENT"
    OTHER = "OTHER"


class Urgency(StrEnum):
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


@dataclass(frozen=True)
class Result:
    category: Category
    urgency: Urgency
    reason: str


class InvalidResultError(Exception):
    """검증 실패 → 완성본에서는 422 (AiResponseError)"""


def parse(llm_text: str | None) -> Result:
    # TODO 1: None 이거나 공백뿐이면 InvalidResultError

    # TODO 2: strip_code_fence 로 코드 블록 벗기고 json.loads(...)
    #         json.JSONDecodeError 가 나면 InvalidResultError("JSON 아님")
    #         결과가 dict 가 아니어도 InvalidResultError

    # TODO 3: reason 이 문자열이 아니거나 공백이면 InvalidResultError  (힌트: _text(root, "reason"))

    # TODO 4: Result(category(...), urgency(...), reason.strip())
    raise NotImplementedError("TODO")


def strip_code_fence(text: str) -> str:
    """```json\\n{...}\\n``` → {...}. 코드 블록이 아니면 그대로(strip)."""
    # TODO 5: "```" 로 시작하면 첫 줄바꿈 다음부터 마지막 "```" 앞까지 (str.find, str.rfind)
    return text.strip()


def category(value: str | None) -> Category:
    """대소문자 무시하고 enum 값으로 (Category("REFUND")). 안 되면(ValueError) 한국어 키워드
    (환불·반품→REFUND, 배송→DELIVERY, 계정·로그인→ACCOUNT, 주문→ORDER, 결제→PAYMENT). 그래도 아니면 OTHER. None 도 OTHER."""
    # TODO 6
    return Category.OTHER


def urgency(value: str | None) -> Urgency:
    """HIGH/높음/긴급 → HIGH, LOW/낮음 → LOW, 그 외·None → NORMAL  (힌트: match 문)"""
    # TODO 7
    return Urgency.NORMAL


def _text(root: dict, field: str) -> str | None:
    v = root.get(field)
    return v if isinstance(v, str) else None
