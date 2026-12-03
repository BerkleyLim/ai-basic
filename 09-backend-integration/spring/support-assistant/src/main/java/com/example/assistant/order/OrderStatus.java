package com.example.assistant.order;

public enum OrderStatus {
    PREPARING,   // 출고 전
    DELAYED,     // 배송 지연 (출고 지연)
    SHIPPING,    // 배송 중
    DELIVERED    // 배송 완료
}
