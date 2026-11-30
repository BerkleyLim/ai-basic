package com.example.assistant.ticket;

import com.example.assistant.common.NotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class TicketService {

    private final TicketRepository ticketRepository;

    public List<TicketDto.Response> findAll() {
        return ticketRepository.findAll().stream().map(TicketDto.Response::from).toList();
    }

    public TicketDto.Response get(Long id) {
        return TicketDto.Response.from(find(id));
    }

    @Transactional
    public TicketDto.Response create(TicketDto.CreateRequest req) {
        Ticket saved = ticketRepository.save(new Ticket(req.customerName(), req.title(), req.content()));
        return TicketDto.Response.from(saved);
    }

    @Transactional
    public TicketDto.Response answer(Long id, TicketDto.AnswerRequest req) {
        Ticket ticket = find(id);
        ticket.answer(req.answer());
        return TicketDto.Response.from(ticket);
    }

    private Ticket find(Long id) {
        return ticketRepository.findById(id)
                .orElseThrow(() -> new NotFoundException("문의를 찾을 수 없습니다. id=" + id));
    }
}
