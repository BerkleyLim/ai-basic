"""Step03 정답: LLM 분류 JSON 검증기.

완성본: python/support-assistant/app/assistant/classify/parser.py
"""

import json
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


KOREAN = {"환불": Category.REFUND, "반품": Category.REFUND, "배송": Category.DELIVERY,
          "계정": Category.ACCOUNT, "로그인": Category.ACCOUNT, "주문": Category.ORDER, "결제": Category.PAYMENT}


def parse(llm_text: str | None) -> Result:
    if llm_text is None or not llm_text.strip():
        raise InvalidResultError("분류 결과가 비어 있습니다.")
    try:
        root = json.loads(strip_code_fence(llm_text))
    except json.JSONDecodeError:
        raise InvalidResultError("JSON 아님") from None
    if not isinstance(root, dict):
        raise InvalidResultError("JSON 객체 아님")
    reason = _text(root, "reason")
    if reason is None or not reason.strip():
        raise InvalidResultError("reason 없음")
    return Result(category(_text(root, "category")), urgency(_text(root, "urgency")), reason.strip())


def strip_code_fence(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        first_newline = t.find("\n")
        last_fence = t.rfind("```")
        if 0 < first_newline < last_fence:
            return t[first_newline + 1:last_fence].strip()
    return t


def category(value: str | None) -> Category:
    if value is None:
        return Category.OTHER
    v = value.strip()
    try:
        return Category(v.upper())
    except ValueError:
        return next((c for word, c in KOREAN.items() if word in v), Category.OTHER)


def urgency(value: str | None) -> Urgency:
    if value is None:
        return Urgency.NORMAL
    match value.strip().upper():
        case "HIGH" | "높음" | "긴급":
            return Urgency.HIGH
        case "LOW" | "낮음":
            return Urgency.LOW
        case _:
            return Urgency.NORMAL


def _text(root: dict, field: str) -> str | None:
    v = root.get(field)
    return v if isinstance(v, str) else None
