"""문의 DTO (Spring 의 TicketDto record + Bean Validation).

Pydantic 모델 = 요청/응답 DTO. 검증 실패 시 FastAPI 가 자동으로 **422** 를 돌려준다 (Spring 은 400).
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel


def _not_blank(v: str) -> str:
    # @NotBlank 와 같게: 빈 문자열·공백만 있는 문자열 거부 (min_length=1 은 "   " 를 통과시킨다)
    if not v.strip():
        raise ValueError("공백일 수 없습니다")
    return v


NotBlank = Annotated[str, AfterValidator(_not_blank)]


class TicketStatus(StrEnum):
    OPEN = "OPEN"          # 접수
    ANSWERED = "ANSWERED"  # 답변 완료
    CLOSED = "CLOSED"      # 종료


class CreateTicketRequest(BaseModel):
    customerName: NotBlank
    title: NotBlank
    content: NotBlank


class AnswerRequest(BaseModel):
    answer: NotBlank


class TicketResponse(BaseModel):
    # 필드 이름을 Spring 응답 JSON 과 같게 (camelCase) → 프론트가 언어를 몰라도 된다
    id: int
    customerName: str
    title: str
    content: str
    status: TicketStatus
    answer: str | None
    createdAt: datetime

    @classmethod
    def from_row(cls, row: dict) -> "TicketResponse":
        return cls(
            id=row["id"], customerName=row["customer_name"], title=row["title"], content=row["content"],
            status=row["status"], answer=row["answer"], createdAt=row["created_at"],
        )
