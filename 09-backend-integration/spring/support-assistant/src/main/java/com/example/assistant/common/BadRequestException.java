package com.example.assistant.common;

/** 요청 값은 형식상 맞지만 처리할 수 없음 (예: 본문에 내용 있는 섹션이 하나도 없음) → 400 */
public class BadRequestException extends RuntimeException {
    public BadRequestException(String message) {
        super(message);
    }
}
