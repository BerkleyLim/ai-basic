"""AI 기능 응답 DTO (Spring 의 AssistantDto)."""

from pydantic import BaseModel


class DraftResponse(BaseModel):
    """답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수"""
    ticketId: int
    draft: str
    model: str
    inputTokens: int
    outputTokens: int
