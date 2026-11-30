package com.example.assistant.assistant;

import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

/** AI 기능 API. 기존 TicketController 는 건드리지 않고 옆에 붙인다. */
@RestController
@RequestMapping("/assistant")
@RequiredArgsConstructor
public class AssistantController {

    private final AssistantService assistantService;

    /** step01: 상담원 화면의 "답변 초안 만들기" 버튼 */
    @PostMapping("/tickets/{ticketId}/draft")
    public AssistantDto.DraftResponse draft(@PathVariable Long ticketId) {
        return assistantService.draft(ticketId);
    }
}
