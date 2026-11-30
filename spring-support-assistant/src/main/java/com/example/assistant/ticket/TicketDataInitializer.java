package com.example.assistant.ticket;

import lombok.RequiredArgsConstructor;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** 연습용 샘플 문의. 테이블이 비어 있을 때만 넣는다. */
@Configuration
@RequiredArgsConstructor
public class TicketDataInitializer {

    private final TicketRepository ticketRepository;

    @Bean
    ApplicationRunner seedTickets() {
        return args -> {
            if (ticketRepository.count() > 0) {
                return;
            }
            ticketRepository.save(new Ticket("김민수", "환불 문의",
                    "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?"));
            ticketRepository.save(new Ticket("이지은", "로그인 오류",
                    "비밀번호를 변경한 뒤로 로그인이 안 됩니다. 계속 비밀번호가 틀렸다고 나와요."));
            ticketRepository.save(new Ticket("박준호", "단체 주문",
                    "다음 달에 회사 행사용으로 50개 정도 주문하려고 하는데 할인이 되나요?"));
        };
    }
}
