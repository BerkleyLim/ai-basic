package com.example.assistant.assistant;

import com.example.assistant.ai.LlmClient;
import com.example.assistant.ai.LlmClient.FinishReason;
import com.example.assistant.ai.LlmClient.LlmRequest;
import com.example.assistant.ai.LlmClient.LlmResult;
import com.example.assistant.assistant.order.OrderFacts;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.order.OrderDto;
import com.example.assistant.order.OrderService;
import com.example.assistant.rag.search.AccessRoles;
import com.example.assistant.rag.search.DocumentRetriever;
import com.example.assistant.rag.search.SearchHit;
import com.example.assistant.ticket.TicketDto;
import com.example.assistant.ticket.TicketService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.Clock;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

/**
 * 고객지원 어시스턴트. 상담원의 "답변 초안 만들기" 를 담당한다 (노트의 SupportAssistantService).
 *
 * step01 : 문의 내용만 보고 LLM 이 초안 작성 (문서 검색 없음)
 * step01b: LLM 호출을 LlmClient 인터페이스 뒤로 → 자체 LLM(기본) / Claude 교체 가능
 * step02 : 스트리밍 초안 (streamDraft) — 글자가 생기는 대로 화면에 흘려보낸다
 * step04 : 주문 문의면 고객 주문을 조회하고, **경과일·규정 적용은 코드(OrderFacts)가 계산**해서 <orders> 로 넘긴다 (워크플로)
 * step07 : 규정 문서를 검색(하이브리드 + 권한 필터 SQL)해서 <documents> 로 넘기고, **출처는 백엔드가 검색 결과로** 붙인다
 *
 * 주의: 이 클래스에는 @Transactional 을 걸지 않는다.
 *   LLM·임베딩 호출은 수 초~수십 초 걸리므로, 트랜잭션 안에서 부르면 그동안 DB 커넥션을 붙잡는다.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AssistantService {

    /** 고객용 초안 근거 조각 수 / 상담원 전용 내부 참고 수 (08 support_service.py 와 같게) */
    static final int DOCUMENT_K = 4;
    static final int INTERNAL_K = 2;

    private final TicketService ticketService;
    private final OrderService orderService;
    private final DocumentRetriever retriever;
    private final LlmClient llmClient;   // 어떤 LLM 인지 모른다 (설정이 결정)
    private final Clock clock;           // 오늘 날짜 (테스트에서 고정할 수 있게 주입)

    /** @param userRole agent | admin (AccessRoles.parse 로 검증된 값) */
    public AssistantDto.DraftResponse draft(Long ticketId, String userRole) {
        // 1~4. 문의 → 주문 사실 → 검색어 → 문서 검색 (DB 는 짧은 조회, 임베딩은 트랜잭션 밖)
        Context ctx = context(ticketId, userRole);
        if (ctx.hits().isEmpty()) {
            return notFound(ticketId, ctx);   // 5. 근거 0건 → LLM 을 부르지 않는다
        }
        // 6. LLM 호출 (트랜잭션 밖)
        LlmResult result = llmClient.generate(request(ctx));
        checkFinish(result);
        return toResponse(ticketId, result, ctx);   // 7. 출처는 검색 결과로
    }

    /**
     * step02: 스트리밍 초안. 글자 조각이 생길 때마다 onToken 으로 넘기고, 끝나면 전체 결과(토큰 수, 출처 등)를 돌려준다.
     * 문서를 못 찾으면 NOT_FOUND 문장을 한 조각으로 흘린다 (LLM 호출 없음).
     */
    public AssistantDto.DraftResponse streamDraft(Long ticketId, String userRole, Consumer<String> onToken) {
        Context ctx = context(ticketId, userRole);
        if (ctx.hits().isEmpty()) {
            onToken.accept(DraftPrompts.NOT_FOUND);
            return notFound(ticketId, ctx);
        }
        LlmResult result = llmClient.stream(request(ctx), onToken);
        checkFinish(result);
        return toResponse(ticketId, result, ctx);
    }

    /** 초안에 필요한 재료 */
    record Context(TicketDto.Response ticket, List<String> orderFacts, String searchQuery,
                   List<SearchHit> hits, List<String> internalRefs) {
    }

    /**
     * 워크플로: 순서는 코드가 정한다 (step04, 05 실측 근거).
     *   1) 문의 조회  2) 주문 관련이면 주문 + OrderFacts  3) 검색어 = 문의 + 주문 상태 힌트
     *   4) hybridSearch(검색어, [agent], 4) — <b>고객용 초안의 근거는 공개(agent) 문서만</b>. 요청자가 admin 이어도 마찬가지
     *   (+) admin 요청이면 내부(admin) 문서를 따로 검색해 internalRefs 로만 돌려준다. LLM 에는 넣지 않는다
     */
    Context context(Long ticketId, String userRole) {
        TicketDto.Response ticket = ticketService.get(ticketId);                                  // 1 (짧은 readOnly 트랜잭션)
        List<OrderDto> orders = SearchQueries.isOrderRelated(ticket.title(), ticket.content())
                ? orderService.findByCustomer(ticket.customerName())                              // 2
                : List.of();
        List<String> facts = OrderFacts.of(orders, LocalDate.now(clock));
        String query = SearchQueries.build(ticket.title(), ticket.content(),
                orders.stream().map(OrderDto::status).toList());                                 // 3

        float[] vector = retriever.embed(query);                                                  // 4 (트랜잭션 밖, 임베딩 1번)
        List<SearchHit> hits = retriever.hybridSearch(query, vector, List.of(AccessRoles.AGENT), DOCUMENT_K);
        List<String> internalRefs = AccessRoles.ADMIN.equals(userRole)
                ? retriever.hybridSearch(query, vector, List.of(AccessRoles.ADMIN), INTERNAL_K).stream()
                        .map(h -> h.title() + " > " + h.section()).distinct().toList()
                : List.of();
        log.info("draft context ticket={} orderRelated={} hits={} internalRefs={} query=\"{}\"",
                ticketId, !orders.isEmpty(), hits.size(), internalRefs.size(), query);
        return new Context(ticket, facts, query, hits, internalRefs);
    }

    private static LlmRequest request(Context ctx) {
        return new LlmRequest(DraftPrompts.SYSTEM_V2,
                DraftPrompts.user(ctx.hits(), ctx.orderFacts(), ctx.ticket().title(), ctx.ticket().content()));
    }

    /**
     * 출처 = 검색 결과에서 (제목, 섹션) 중복 제거, 검색 순서 유지. <b>LLM 출력에서 뽑지 않는다</b>
     * (LLM 은 출처를 지어내거나 빠뜨린다. 백엔드는 "실제로 넣어 준 조각" 을 정확히 안다).
     * 문서 id 는 넣지 않는다 — 재등록하면 바뀐다 (step06 발견). sourceUri 가 안정적인 식별자.
     */
    static List<AssistantDto.Source> sources(List<SearchHit> hits) {
        Map<String, AssistantDto.Source> unique = new LinkedHashMap<>();
        for (SearchHit h : hits) {
            unique.putIfAbsent(h.title() + "\u0000" + h.section(), new AssistantDto.Source(h.title(), h.section(), h.sourceUri()));
        }
        return List.copyOf(unique.values());
    }

    private static void checkFinish(LlmResult result) {
        if (result.finishReason() == FinishReason.REFUSAL) {
            throw new AiResponseException("AI 가 요청을 거절했습니다.");
        }
        if (result.finishReason() == FinishReason.LENGTH) {
            throw new AiResponseException("답변이 길이 제한으로 잘렸습니다. max-tokens 를 늘려주세요.");
        }
    }

    private static AssistantDto.DraftResponse notFound(Long ticketId, Context ctx) {
        log.warn("draft not_found ticket={} query=\"{}\" (LLM 호출 안 함)", ticketId, ctx.searchQuery());
        return new AssistantDto.DraftResponse(ticketId, DraftPrompts.NOT_FOUND, null, 0, 0,
                ctx.orderFacts(), ctx.searchQuery(), List.of(), ctx.internalRefs());
    }

    private static AssistantDto.DraftResponse toResponse(Long ticketId, LlmResult result, Context ctx) {
        return new AssistantDto.DraftResponse(
                ticketId,
                result.text(),
                result.model(),
                result.inputTokens(),
                result.outputTokens(),
                ctx.orderFacts(),
                ctx.searchQuery(),
                sources(ctx.hits()),
                ctx.internalRefs()
        );
    }
}
