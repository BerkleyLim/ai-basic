package com.example.assistant.assistant.classify;

/** 문의 카테고리 (step03). LLM 은 이 값 중 하나만 고를 수 있다 (JSON 스키마 enum). */
public enum TicketCategory {
    REFUND,     // 환불·반품
    DELIVERY,   // 배송
    ACCOUNT,    // 계정·로그인
    ORDER,      // 주문·단체 주문
    PAYMENT,    // 결제·영수증
    OTHER       // 기타 / 모르겠음
}
