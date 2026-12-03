package com.example.assistant.order;

import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

/** 기존 주문 시스템의 조회 API 역할 (step04). AI 쪽은 이 서비스로 **읽기만** 한다. */
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class OrderService {

    private final CustomerOrderRepository repository;

    public List<OrderDto> findByCustomer(String customerName) {
        return repository.findByCustomerNameOrderByOrderedAtDesc(customerName).stream().map(OrderDto::from).toList();
    }

    /** step05: 주문번호로 1건 (MCP 툴 get_order_status) */
    public Optional<OrderDto> findById(Long orderId) {
        return repository.findById(orderId).map(OrderDto::from);
    }
}
