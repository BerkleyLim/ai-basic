"""LLM 이 돌려준 분류 JSON → 검증된 결과 (step03, Spring 의 ClassificationParser 와 같은 동작).

JSON 스키마로 생성을 제한해도 **백엔드는 다시 검증**한다 (스키마 미지원 서빙 엔진, 모델 교체 등).
작은 자체 LLM 이 실제로 자주 하는 것들을 받아 준다:
  - ```json ... ``` 코드 블록으로 감싸기          → 벗겨서 해석
  - "refund", "환불" 처럼 대소문자·한국어로 쓰기    → enum 으로 매핑
  - 목록에 없는 카테고리                          → OTHER (분류 실패로 막지 않는다)
  - JSON 자체가 깨짐, reason 없음                 → AiResponseError (422)

순수 함수 → 단위 테스트 (python/practice step03 실습 대상).
Pydantic 모델로 바로 검증(model_validate_json)할 수도 있지만, 그러면 "환불" → REFUND 같은 관대한 매핑을
validator 로 따로 써야 한다. Spring 과 같은 모양으로 비교하려고 손으로 쓴다.
"""

import json
from dataclasses import dataclass

from app.assistant.classify.models import TicketCategory, Urgency
from app.common.errors import AiResponseError

KOREAN = {
    "환불": TicketCategory.REFUND, "반품": TicketCategory.REFUND,
    "배송": TicketCategory.DELIVERY,
    "계정": TicketCategory.ACCOUNT, "로그인": TicketCategory.ACCOUNT,
    "주문": TicketCategory.ORDER,
    "결제": TicketCategory.PAYMENT,
}


@dataclass(frozen=True)
class ClassificationResult:
    category: TicketCategory
    urgency: Urgency
    reason: str


def parse(llm_text: str | None) -> ClassificationResult:
    if llm_text is None or not llm_text.strip():
        raise AiResponseError("분류 결과가 비어 있습니다.")
    try:
        root = json.loads(strip_code_fence(llm_text))
    except json.JSONDecodeError:
        raise AiResponseError("분류 결과가 JSON 이 아닙니다.") from None
    if not isinstance(root, dict):
        raise AiResponseError("분류 결과가 JSON 객체가 아닙니다.")
    reason = _text(root, "reason")
    if reason is None or not reason.strip():
        raise AiResponseError("분류 근거(reason)가 없습니다.")
    return ClassificationResult(category(_text(root, "category")), urgency(_text(root, "urgency")), reason.strip())


def strip_code_fence(text: str) -> str:
    """```json\\n{...}\\n``` → {...}"""
    t = text.strip()
    if t.startswith("```"):
        first_newline = t.find("\n")
        last_fence = t.rfind("```")
        if 0 < first_newline < last_fence:
            return t[first_newline + 1:last_fence].strip()
    return t


def category(value: str | None) -> TicketCategory:
    if value is None:
        return TicketCategory.OTHER
    v = value.strip()
    try:
        return TicketCategory(v.upper())
    except ValueError:
        return next((c for word, c in KOREAN.items() if word in v), TicketCategory.OTHER)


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
