package com.example.assistant.rag.search;

import com.example.assistant.common.BadRequestException;

import java.util.List;

/**
 * 요청자 권한 → 볼 수 있는 문서 권한 목록 (step07).
 *
 * ⚠️ 연습용 자리표시자: 이 앱에는 로그인(인증)이 없어서 요청 헤더 X-User-Role 을 그대로 믿는다.
 * 운영에서는 <b>절대</b> 이렇게 하지 않는다 — 누구나 헤더에 admin 을 넣을 수 있다.
 * 인증 토큰(Spring Security 의 Authentication)에서 권한을 꺼내 이 자리에 넣는다.
 *
 *   agent → [agent]          (상담원: 공개 문서만)
 *   admin → [agent, admin]   (관리자: 내부 문서까지)
 */
public final class AccessRoles {

    public static final String HEADER = "X-User-Role";
    public static final String AGENT = "agent";
    public static final String ADMIN = "admin";

    private AccessRoles() {
    }

    /** 헤더 값 검증. 없으면 agent */
    public static String parse(String header) {
        if (header == null || header.isBlank()) return AGENT;
        String role = header.strip();
        if (!role.equals(AGENT) && !role.equals(ADMIN)) {
            throw new BadRequestException(HEADER + " 는 agent 또는 admin 이어야 합니다: " + header);
        }
        return role;
    }

    public static List<String> visibleTo(String role) {
        return ADMIN.equals(role) ? List.of(AGENT, ADMIN) : List.of(AGENT);
    }
}
