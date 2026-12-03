package com.example.assistant.assistant;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Clock;

/** 오늘 날짜를 Bean 으로 (step04). 업무 규칙(경과일) 테스트에서 고정 Clock 으로 바꿔 끼울 수 있다. */
@Configuration
public class ClockConfig {

    @Bean
    Clock clock() {
        return Clock.systemDefaultZone();
    }
}
