package com.example.assistant.assistant.classify;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

/**
 * 문의 분류 결과 (step03). 기존 support.ticket 테이블은 건드리지 않고 **옆 테이블**에 붙인다.
 * 문의 1건당 최신 분류 1건 (다시 분류하면 덮어쓴다). 어떤 모델이 분류했는지 같이 남긴다 (모델 교체 후 비교용).
 */
@Entity
@Table(name = "ticket_classification", schema = "support",
        uniqueConstraints = @UniqueConstraint(columnNames = "ticket_id"))
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class TicketClassification {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "ticket_id", nullable = false)
    private Long ticketId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TicketCategory category;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Urgency urgency;

    @Column(nullable = false, columnDefinition = "TEXT")
    private String reason;

    @Column(nullable = false)
    private String model;

    @Column(nullable = false)
    private LocalDateTime classifiedAt;

    public TicketClassification(Long ticketId) {
        this.ticketId = ticketId;
    }

    public void update(ClassificationParser.Result result, String model) {
        this.category = result.category();
        this.urgency = result.urgency();
        this.reason = result.reason();
        this.model = model;
        this.classifiedAt = LocalDateTime.now();
    }
}
