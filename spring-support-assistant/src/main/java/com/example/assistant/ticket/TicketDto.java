package com.example.assistant.ticket;

import jakarta.validation.constraints.NotBlank;

import java.time.LocalDateTime;

public final class TicketDto {

    private TicketDto() {
    }

    public record CreateRequest(
            @NotBlank String customerName,
            @NotBlank String title,
            @NotBlank String content
    ) {
    }

    public record AnswerRequest(@NotBlank String answer) {
    }

    public record Response(
            Long id,
            String customerName,
            String title,
            String content,
            TicketStatus status,
            String answer,
            LocalDateTime createdAt
    ) {
        public static Response from(Ticket t) {
            return new Response(t.getId(), t.getCustomerName(), t.getTitle(), t.getContent(),
                    t.getStatus(), t.getAnswer(), t.getCreatedAt());
        }
    }
}
