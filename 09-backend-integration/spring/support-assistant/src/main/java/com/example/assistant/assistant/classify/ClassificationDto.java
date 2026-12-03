package com.example.assistant.assistant.classify;

import java.time.LocalDateTime;

public record ClassificationDto(Long ticketId, TicketCategory category, Urgency urgency, String reason,
                                String model, LocalDateTime classifiedAt) {

    static ClassificationDto from(TicketClassification c) {
        return new ClassificationDto(c.getTicketId(), c.getCategory(), c.getUrgency(), c.getReason(), c.getModel(), c.getClassifiedAt());
    }
}
