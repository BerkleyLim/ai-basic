"""AI 기능 응답 DTO (Spring 의 AssistantDto)."""

from pydantic import BaseModel


class DraftResponse(BaseModel):
    """답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수 + (step04) 초안에 쓴 주문 사실 — 상담원이 근거를 확인"""
    ticketId: int
    draft: str
    model: str
    inputTokens: int
    outputTokens: int
    orderFacts: list[str] = []   # 주문 관련 문의가 아니면 빈 목록 (Pydantic 은 기본값 [] 를 요청마다 복사한다)
