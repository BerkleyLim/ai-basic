package com.example.assistant.order;

import java.time.LocalDate;

public record OrderDto(Long orderId, String customerName, String item, int quantity, OrderStatus status,
                       LocalDate orderedAt, LocalDate deliveredAt, String carrierNote) {

    static OrderDto from(CustomerOrder o) {
        return new OrderDto(o.getId(), o.getCustomerName(), o.getItem(), o.getQuantity(), o.getStatus(),
                o.getOrderedAt(), o.getDeliveredAt(), o.getCarrierNote());
    }
}
