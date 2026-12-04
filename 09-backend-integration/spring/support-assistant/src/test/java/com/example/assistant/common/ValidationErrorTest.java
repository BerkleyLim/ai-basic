package com.example.assistant.common;

import com.example.assistant.ticket.TicketController;
import com.example.assistant.ticket.TicketService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * step10: 입력 검증 오류를 세 언어 같은 모양으로 — 400 Problem Details + errors[{field, message}].
 * 전에는 Boot 기본 오류 JSON(detail 없음)이 나가서 상담원 화면이 "HTTP 400" 밖에 못 보여 줬다.
 */
@WebMvcTest(TicketController.class)
class ValidationErrorTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    TicketService ticketService;

    @Test
    void 빈_필드는_400_ProblemDetail_과_필드별_errors() throws Exception {
        mvc.perform(post("/tickets").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerName\":\" \",\"title\":\"t\",\"content\":\"c\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.detail").value("Invalid request content."))
                .andExpect(jsonPath("$.errors[0].field").value("customerName"))
                .andExpect(jsonPath("$.errors[0].message").isString())
                .andExpect(jsonPath("$.timestamp").doesNotExist());
        verifyNoInteractions(ticketService);
    }

    @Test
    void JSON_이_아니면_400() throws Exception {
        mvc.perform(post("/tickets").contentType(MediaType.APPLICATION_JSON).content("{not json"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.detail").value("요청 본문이 올바른 JSON 이 아닙니다."));
    }

    @Test
    void 경로_변수가_숫자가_아니면_400() throws Exception {
        mvc.perform(get("/tickets/abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.detail").value("id 는 양의 정수여야 합니다: abc"));
    }
}
