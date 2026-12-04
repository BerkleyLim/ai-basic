package com.example.assistant.common;

import com.example.assistant.ticket.TicketController;
import com.example.assistant.ticket.TicketService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.MediaType;
import org.springframework.jdbc.CannotGetJdbcConnectionException;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.CannotCreateTransactionException;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * step10 후속: 운영 중 DB 장애 → 503 + stage=db (세 언어 같은 모양).
 * 컨테이너 실측에서 Spring 은 Boot 기본 JSON 500 을 36초 뒤에 줬다 (Hikari 기본 30초 대기).
 */
@WebMvcTest(TicketController.class)
class DbErrorTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    TicketService ticketService;

    @Test
    void 트랜잭션_시작에서_커넥션을_못_얻으면_503_stage_db() throws Exception {
        when(ticketService.findAll()).thenThrow(new CannotCreateTransactionException("Could not open JPA EntityManager"));
        mvc.perform(get("/tickets"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.stage").value("db"))
                .andExpect(jsonPath("$.detail").value("DB 에 연결할 수 없습니다. 잠시 후 다시 시도해주세요."));
    }

    @Test
    void 트랜잭션_밖_조회의_연결_실패도_503() throws Exception {
        when(ticketService.get(1L)).thenThrow(new CannotGetJdbcConnectionException("Failed to obtain JDBC Connection"));
        mvc.perform(get("/tickets/1"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.stage").value("db"));
    }

    @Test
    void 제약_위반_같은_SQL_문제는_503_으로_바꾸지_않는다() {
        when(ticketService.get(2L)).thenThrow(new DataIntegrityViolationException("dup"));
        // 우리 핸들러가 안 잡는다 → MockMvc 에서는 예외가 그대로 올라온다 (실제 서버에서는 500)
        assertThatThrownBy(() -> mvc.perform(get("/tickets/2"))).hasRootCauseInstanceOf(DataIntegrityViolationException.class);
    }
}
