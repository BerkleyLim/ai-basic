package com.example.assistant.order;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.LocalDate;

/**
 * 주문 (step04). **기존 주문 시스템**을 흉내 낸 조회 전용 샘플 — AI 쪽은 읽기만 한다.
 * 실무에서는 이 자리에 기존 주문 API·DB 뷰가 온다 (DESIGN.md: 문의·주문 조회는 조회 전용).
 * 데이터는 02 단계 MCP 서버의 샘플(support_data.py)과 같다.
 */
@Entity
@Table(name = "customer_order", schema = "support")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class CustomerOrder {

    @Id
    private Long id;                 // 주문번호 (1001 ...) — 기존 시스템의 번호를 그대로

    @Column(nullable = false)
    private String customerName;

    @Column(nullable = false)
    private String item;

    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false)
    private LocalDate orderedAt;

    private LocalDate deliveredAt;   // 배송완료일 (배송 전이면 null)

    private String carrierNote;

    public CustomerOrder(Long id, String customerName, String item, int quantity, OrderStatus status,
                         LocalDate orderedAt, LocalDate deliveredAt, String carrierNote) {
        this.id = id;
        this.customerName = customerName;
        this.item = item;
        this.quantity = quantity;
        this.status = status;
        this.orderedAt = orderedAt;
        this.deliveredAt = deliveredAt;
        this.carrierNote = carrierNote;
    }
}
