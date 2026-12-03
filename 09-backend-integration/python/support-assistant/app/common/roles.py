"""요청자 권한 (step07). **연습용 자리표시자**: 이 앱에는 인증(로그인)이 없어서 `X-User-Role` 헤더를 그대로 믿는다.

운영에서는 절대 이렇게 하지 않는다 — 헤더는 누구나 바꿔 보낼 수 있다.
인증 토큰(JWT 등)의 권한을 서버가 꺼내 쓴다 (Spring Security 의 `Authentication.getAuthorities()` 자리).
"""

from fastapi import Header

from app.common.errors import BadRequestError

AGENT = "agent"   # 상담원: 공개(agent) 문서만
ADMIN = "admin"   # 관리자: 공개 + 내부(admin) 문서


def user_role(x_user_role: str | None = Header(default=None)) -> str:
    """Depends 용. 헤더가 없으면 agent. agent|admin 이 아니면 400 (모르는 값을 조용히 agent 로 바꾸지 않는다)."""
    role = (x_user_role or AGENT).strip().lower()
    if role not in (AGENT, ADMIN):
        raise BadRequestError("X-User-Role 은 agent 또는 admin 이어야 합니다.")
    return role


def readable_roles(role: str) -> list[str]:
    """이 권한으로 볼 수 있는 문서의 access_role 목록 → 검색 SQL 의 `access_role = ANY(...)` 에 그대로."""
    return [AGENT, ADMIN] if role == ADMIN else [AGENT]
