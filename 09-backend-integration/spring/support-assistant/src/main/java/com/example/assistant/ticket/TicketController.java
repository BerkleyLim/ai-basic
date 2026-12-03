package com.example.assistant.ticket;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/** step00: AI 없는 "기존 서비스" API. 여기에 AI 기능을 단계별로 붙여 나간다. */
@RestController
@RequestMapping("/tickets")
@RequiredArgsConstructor
public class TicketController {

    private final TicketService ticketService;

    @GetMapping
    public List<TicketDto.Response> findAll() {
        return ticketService.findAll();
    }

    @GetMapping("/{id}")
    public TicketDto.Response get(@PathVariable Long id) {
        return ticketService.get(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public TicketDto.Response create(@RequestBody @Valid TicketDto.CreateRequest req) {
        return ticketService.create(req);
    }

    /** 상담원이 (AI 초안을 검토/수정한 뒤) 최종 답변을 등록 */
    @PostMapping("/{id}/answer")
    public TicketDto.Response answer(@PathVariable Long id, @RequestBody @Valid TicketDto.AnswerRequest req) {
        return ticketService.answer(id, req);
    }
}
