package com.example.assistant.rag.search;

/**
 * 문서 검색 실패 (질문 임베딩 실패 또는 검색 SQL 실패) → 503 + stage=search (step07, DESIGN 5).
 *
 * 등록(step06)의 임베딩 실패는 stage=embedding 이지만, 초안 만들기 중에는 "검색 단계에서 멈췄다" 가 운영자에게
 * 더 쓸모 있는 정보다 (08 의 search_error). 원인(임베딩 서버 다운 등)은 cause 와 로그에 남긴다.
 */
public class SearchUnavailableException extends RuntimeException {
    public SearchUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
