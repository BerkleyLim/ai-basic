package com.example.assistant.order;

import lombok.RequiredArgsConstructor;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.LocalDate;
import java.util.List;

/** 연습용 샘플 주문 (02 MCP 서버의 support_data.py 와 같은 데이터). 테이블이 비어 있을 때만. */
@Configuration
@RequiredArgsConstructor
public class OrderDataInitializer {

    private final CustomerOrderRepository repository;

    @Bean
    ApplicationRunner seedOrders() {
        return args -> {
            if (repository.count() > 0) {
                return;
            }
            repository.saveAll(List.of(
                    new CustomerOrder(1001L, "김민수", "무선 이어폰", 1, OrderStatus.DELAYED,
                            LocalDate.of(2026, 11, 21), null, "물류센터 출고 지연"),
                    new CustomerOrder(1002L, "김민수", "충전 케이블", 2, OrderStatus.DELIVERED,
                            LocalDate.of(2026, 10, 2), LocalDate.of(2026, 10, 4), null),
                    new CustomerOrder(1003L, "이지은", "노트북 파우치", 1, OrderStatus.SHIPPING,
                            LocalDate.of(2026, 11, 29), null, null)));
        };
    }
}
