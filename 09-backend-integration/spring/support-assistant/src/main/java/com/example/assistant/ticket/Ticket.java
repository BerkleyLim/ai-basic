package com.example.assistant.ticket;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

/**
 * 고객 문의. "기존 서비스의 데이터" 역할.
 * support 스키마에 저장 (rag 스키마와 분리 → docs/notes/rag-support-assistant.md 의 멀티 스키마 구성)
 */
@Entity
@Table(name = "ticket", schema = "support")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Ticket {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerName;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false, columnDefinition = "TEXT")
    private String content;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TicketStatus status;

    /** 상담원이 최종 발송한 답변 (AI 초안을 검토/수정한 결과) */
    @Column(columnDefinition = "TEXT")
    private String answer;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    public Ticket(String customerName, String title, String content) {
        this.customerName = customerName;
        this.title = title;
        this.content = content;
        this.status = TicketStatus.OPEN;
        this.createdAt = LocalDateTime.now();
    }

    public void answer(String answer) {
        this.answer = answer;
        this.status = TicketStatus.ANSWERED;
    }
}
