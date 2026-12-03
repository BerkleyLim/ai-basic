package com.example.assistant.assistant.classify;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface TicketClassificationRepository extends JpaRepository<TicketClassification, Long> {
    Optional<TicketClassification> findByTicketId(Long ticketId);
}
