package com.example.assistant.assistant.mcp;

import com.example.assistant.common.NotFoundException;
import com.example.assistant.order.OrderDto;
import com.example.assistant.order.OrderService;
import com.example.assistant.ticket.TicketDto;
import com.example.assistant.ticket.TicketService;
import com.example.assistant.ticket.TicketStatus;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

import java.util.List;

/**
 * 이 앱의 조회 기능을 MCP 툴로 노출 (step05). Claude Code · Codex · 다른 앱의 LLM 이 붙어서 쓴다.
 *
 * 02 단계에서는 Python 으로 **별도 MCP 서버**를 만들었다. 여기서는 **기존 백엔드가 자기 기능을 툴로 내놓는** 실무 패턴:
 *   - 툴은 기존 Service 를 그대로 호출한다 (비즈니스 로직 중복 없음, 권한·트랜잭션도 그대로)
 *   - **조회만** 노출한다. 답변 등록·환불 같은 쓰기 툴은 없다 (LLM 이 잘못 골라도 데이터가 안 바뀌게 — 05 Agent)
 *   - 툴 설명(description)은 API 문서이자 프롬프트 (02 실습 ex04: 설명이 선택을 바꾼다)
 *
 * Spring 으로 치면 @RestController 의 메서드를 LLM 용으로 한 번 더 노출한 것. 엔드포인트: POST /mcp (Streamable HTTP)
 * 없는 데이터는 예외 → MCP 의 is_error 결과로 클라이언트에 전달된다.
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class SupportMcpTools {

    private final TicketService ticketService;
    private final OrderService orderService;

    @McpTool(name = "get_ticket", description = "고객 문의 1건을 ID 로 조회한다. 문의 제목, 내용, 고객 이름, 처리 상태를 돌려준다.")
    public TicketDto.Response getTicket(@McpToolParam(description = "문의 ID", required = true) Long ticketId) {
        log.info("mcp tool=get_ticket ticketId={}", ticketId);
        return ticketService.get(ticketId);   // 없으면 NotFoundException → is_error
    }

    @McpTool(name = "list_open_tickets", description = "아직 처리되지 않은(OPEN) 문의 목록을 조회한다. 문의 ID, 고객 이름, 제목만 돌려준다.")
    public List<OpenTicket> listOpenTickets() {
        log.info("mcp tool=list_open_tickets");
        return ticketService.findAll().stream()
                .filter(t -> t.status() == TicketStatus.OPEN)
                .map(t -> new OpenTicket(t.id(), t.customerName(), t.title()))
                .toList();
    }

    @McpTool(name = "get_customer_orders", description = "고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문·배송·환불 문의에 사용.")
    public List<OrderDto> getCustomerOrders(@McpToolParam(description = "고객 이름 (예: 김민수)", required = true) String customerName) {
        log.info("mcp tool=get_customer_orders customerName={}", customerName);
        return orderService.findByCustomer(customerName);
    }

    @McpTool(name = "get_order_status", description = "주문번호로 주문 1건의 상품, 수량, 배송 상태, 주문일, 배송완료일을 조회한다.")
    public OrderDto getOrderStatus(@McpToolParam(description = "주문번호 (예: 1001)", required = true) Long orderId) {
        log.info("mcp tool=get_order_status orderId={}", orderId);
        return orderService.findById(orderId)
                .orElseThrow(() -> new NotFoundException("주문 %d 를 찾을 수 없습니다".formatted(orderId)));
    }

    /** 목록용 요약 (내용은 빼서 LLM 입력을 줄인다) */
    public record OpenTicket(Long id, String customerName, String title) {
    }
}
