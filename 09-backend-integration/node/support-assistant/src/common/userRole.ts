/**
 * 요청한 사람의 권한 (step07). 지금은 `X-User-Role` 헤더로 받는다.
 *
 * ⚠️ **인증(로그인)이 없는 연습용 자리표시자**다 — 누구나 헤더에 admin 을 쓸 수 있다.
 * 운영에서는 인증 토큰(JWT 등, = Spring Security 의 Authentication)에 든 권한으로 바꿔야 한다.
 * 그래도 "권한 → 검색 SQL 의 WHERE" 로 이어지는 길은 지금과 같다 (바뀌는 건 권한을 어디서 읽느냐뿐).
 */
import { BadRequestError } from './errors';

export const USER_ROLES = ['agent', 'admin'] as const;
export type UserRole = (typeof USER_ROLES)[number];

/**
 * 헤더값 → 권한. 없으면 가장 좁은 agent. agent|admin 이 아닌 값(오타 포함)은 **400** —
 * 조용히 agent 로 바꾸면 "admin 으로 보냈는데 왜 내부 참고가 없지?" 를 찾기 어렵다 (세 언어 공통 규칙).
 */
export function userRole(header: string | undefined): UserRole {
  const value = header?.trim().toLowerCase();
  if (!value) return 'agent';
  if ((USER_ROLES as readonly string[]).includes(value)) return value as UserRole;
  throw new BadRequestError(`X-User-Role 은 agent 또는 admin 이어야 합니다: ${header}`);
}

/** 이 권한으로 볼 수 있는 문서 access_role 목록 (= 08 의 roles). admin 은 공개 문서도 본다 */
export function visibleRoles(role: UserRole): string[] {
  return role === 'admin' ? ['agent', 'admin'] : ['agent'];
}
