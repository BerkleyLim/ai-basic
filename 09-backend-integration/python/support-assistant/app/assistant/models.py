"""AI 기능 응답 DTO (Spring 의 AssistantDto)."""

from pydantic import BaseModel


class Source(BaseModel):
    """step07: 초안의 근거 문서 — **백엔드가** 검색 결과로 붙인다 (LLM 출력에서 뽑지 않는다).
    문서 id 는 넣지 않는다: 재등록(교체)하면 id 가 바뀐다 (step06 실측 1~4 → 5~8). sourceUri 가 안 바뀌는 기준."""
    title: str
    section: str
    sourceUri: str


class ViolationDto(BaseModel):
    """step08: 출력 가드레일 위반 한 건. rule = password_request | claimed_action | foreign_script | internal_leak
    | invented_contact | placeholder, evidence = 초안에서 걸린 글자 그대로"""
    rule: str
    evidence: str


class DraftResponse(BaseModel):
    """답변 초안 + 어떤 모델이 썼는지 + 비용/용량 추적용 토큰 수 + (step04) 초안에 쓴 주문 사실 — 상담원이 근거를 확인"""
    ticketId: int
    draft: str
    model: str                     # 검색 0건이라 LLM 을 안 불렀으면 "" (토큰도 0)
    inputTokens: int
    outputTokens: int
    orderFacts: list[str] = []     # 주문 관련 문의가 아니면 빈 목록 (Pydantic 은 기본값 [] 를 요청마다 복사한다)
    sources: list[Source] = []     # step07: 검색 순서 그대로, (title, section) 중복 제거
    searchQuery: str = ""          # step07: 실제로 검색에 쓴 말 (문의 + 주문 상태 힌트) — 검색이 이상할 때 먼저 볼 곳
    internalRefs: list[str] = []   # step07: X-User-Role: admin 일 때만 "제목 > 섹션". LLM 에는 넣지 않는다
    # step08: 가드레일. 위반이 있어도 초안은 그대로 준다 (차단·수정 안 함) → 상담원이 검토. 자동 발송 금지
    needsReview: bool = False      # = violations 가 있거나 injectionSuspected
    violations: list[ViolationDto] = []
    piiMasked: list[str] = []      # 입력에서 가린 개인정보 종류 ("전화번호" 등). 가린 글이 검색어·프롬프트에 들어갔다
    injectionSuspected: bool = False   # 지시 탈취 문구 감지 (차단 아님, 표시 + 로그)
