package com.example.assistant.assistant;

import com.example.assistant.ai.LlmClient;
import com.example.assistant.ai.LlmClient.FinishReason;
import com.example.assistant.ai.LlmClient.LlmRequest;
import com.example.assistant.ai.LlmClient.LlmResult;
import com.example.assistant.assistant.guardrail.DraftGuardrails;
import com.example.assistant.assistant.guardrail.Violation;
import com.example.assistant.assistant.order.OrderFacts;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.ops.DraftMonitor;
import com.example.assistant.ops.DraftTrace;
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
import java.util.function.Function;

/**
 * 고객지원 어시스턴트. 상담원의 "답변 초안 만들기" 를 담당한다 (노트의 SupportAssistantService).
 *
 * step01 : 문의 내용만 보고 LLM 이 초안 작성 (문서 검색 없음)
 * step01b: LLM 호출을 LlmClient 인터페이스 뒤로 → 자체 LLM(기본) / Claude 교체 가능
 * step02 : 스트리밍 초안 (streamDraft) — 글자가 생기는 대로 화면에 흘려보낸다
 * step04 : 주문 문의면 고객 주문을 조회하고, **경과일·규정 적용은 코드(OrderFacts)가 계산**해서 <orders> 로 넘긴다 (워크플로)
 * step07 : 규정 문서를 검색(하이브리드 + 권한 필터 SQL)해서 <documents> 로 넘기고, **출처는 백엔드가 검색 결과로** 붙인다
 * step08 : 가드레일 — 입력(개인정보 가림, 인젝션 표시) · 관련성 문턱(벡터 유사도 0.55 미만이면 LLM 안 부름) ·
 *           출력 검사(6규칙 → needsReview). <b>막거나 고치지 않고</b> 상담원 검토 표시만 한다 (자동 발송 금지)
 * step09 : 운영 — 요청마다 DraftTrace 로 단계별 시간·TTFT·토큰을 재고, 끝나면(성공·실패 모두) DraftMonitor 가
 *           지표(llm_requests_total{outcome} 등, 08 과 같은 이름)와 구조화 로그 한 줄로 남긴다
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
    private final DraftGuardrails guardrails;   // step08: 입력·출력 검사, 관련성 문턱
    private final DraftMonitor monitor;         // step09: 지표 + 구조화 로그

    /** @param userRole agent | admin (AccessRoles.parse 로 검증된 값) */
    public AssistantDto.DraftResponse draft(Long ticketId, String userRole) {
        return observed(new DraftTrace(ticketId, false), trace -> {
            // 1~4. 문의 → 주문 사실 → 검색어 → 문서 검색 (DB 는 짧은 조회, 임베딩은 트랜잭션 밖)
            Context ctx = context(ticketId, userRole, trace);
            if (ctx.hits().isEmpty()) {
                trace.end();
                return notFound(ticketId, ctx);   // 5. 근거 없음 / 관련성 문턱 미만 → LLM 을 부르지 않는다
            }
            // 6. LLM 호출 (트랜잭션 밖). 한 번에 받는 호출이라 TTFT 는 없다 (스트림만 잰다)
            trace.next("llm");
            LlmResult result = llmClient.generate(request(ticketId, ctx));
            trace.llmResult(result);
            trace.end();
            checkFinish(result);
            return toResponse(ticketId, result, ctx);   // 7. 출처는 검색 결과로 + 8. 출력 검사
        });
    }

    /**
     * step09: 초안 요청 하나를 감싸서, 끝나면 성공·실패 모두 DraftMonitor 로 (지표 + 구조화 로그).
     * 예외는 그대로 다시 던진다 → HTTP 상태·SSE error 이벤트는 step07 까지와 같다.
     */
    private AssistantDto.DraftResponse observed(DraftTrace trace, Function<DraftTrace, AssistantDto.DraftResponse> body) {
        AssistantDto.DraftResponse result;
        try {
            result = body.apply(trace);
        } catch (RuntimeException e) {
            monitor.record(trace, null, e);
            throw e;
        }
        monitor.record(trace, result, null);
        return result;
    }

    /**
     * step02: 스트리밍 초안. 글자 조각이 생길 때마다 onToken 으로 넘기고, 끝나면 전체 결과(토큰 수, 출처 등)를 돌려준다.
     * 문서를 못 찾으면 NOT_FOUND 문장을 한 조각으로 흘린다 (LLM 호출 없음).
     * step08: 출력 검사는 토큰을 <b>다 보낸 뒤 전체 텍스트로</b> 한다 (조각 단위로는 "비밀번호를 알려" + "주세요" 를 못 잡는다).
     *         결과는 done 이벤트로 → 화면은 이미 보여 준 초안 위에 "검토 필요" 표시를 붙인다.
     */
    public AssistantDto.DraftResponse streamDraft(Long ticketId, String userRole, Consumer<String> onToken) {
        return observed(new DraftTrace(ticketId, true), trace -> {
            Context ctx = context(ticketId, userRole, trace);
            if (ctx.hits().isEmpty()) {
                trace.end();
                onToken.accept(DraftPrompts.NOT_FOUND);
                return notFound(ticketId, ctx);
            }
            trace.next("llm");
            LlmResult result = llmClient.stream(request(ticketId, ctx), token -> {
                trace.firstToken();   // step09: TTFT = LLM 단계 시작 → 첫 조각 (상담원이 "멈췄나?" 를 느끼는 시간)
                onToken.accept(token);
            });
            trace.llmResult(result);
            trace.end();
            checkFinish(result);
            return toResponse(ticketId, result, ctx);
        });
    }

    /**
     * 초안에 필요한 재료.
     * @param input         step08 입력 가드레일 결과 (가린 제목·본문 — LLM·검색에는 이것만 쓴다)
     * @param bestSimilarity 고객용 문서 중 벡터 유사도 최고값 (문서가 없으면 -1)
     * @param hits          LLM 에 넣을 근거. 관련성 문턱 미만이면 빈 목록
     */
    record Context(TicketDto.Response ticket, DraftGuardrails.Input input, List<String> orderFacts, String searchQuery,
                   double bestSimilarity, List<SearchHit> hits, List<String> internalRefs) {
    }

    /**
     * 워크플로: 순서는 코드가 정한다 (step04, 05 실측 근거).
     *   1) 문의 조회  (+step08) 개인정보 가림·인젝션 표시 — 이후 단계는 <b>가린 제목·본문만</b> 쓴다
     *   2) 주문 관련이면 주문 + OrderFacts  3) 검색어 = 문의 + 주문 상태 힌트
     *   (+step08) 관련성 문턱: vectorSearch(벡터, [agent], 1) 의 유사도가 minSimilarity 미만이면 근거 없음 (hybrid 점수는 RRF 라 유사도가 아니다)
     *   4) hybridSearch(검색어, [agent], 4) — <b>고객용 초안의 근거는 공개(agent) 문서만</b>. 요청자가 admin 이어도 마찬가지
     *   (+) admin 요청이면 내부(admin) 문서를 따로 검색해 internalRefs 로만 돌려준다. LLM 에는 넣지 않는다
     */
    Context context(Long ticketId, String userRole, DraftTrace trace) {
        TicketDto.Response ticket = ticketService.get(ticketId);                                  // 1 (짧은 readOnly 트랜잭션)
        DraftGuardrails.Input input = guardrails.input(ticket.title(), ticket.content());        // 1+ 입력 가드레일
        if (!input.piiMasked().isEmpty()) {
            log.info("guardrail pii_masked ticket={} kinds={}", ticketId, input.piiMasked());
        }
        if (input.injectionSuspected()) {
            log.warn("guardrail injection_suspected ticket={} patterns={}", ticketId, input.injection());
        }
        List<OrderDto> orders = SearchQueries.isOrderRelated(input.title(), input.content())
                ? orderService.findByCustomer(ticket.customerName())                              // 2
                : List.of();
        List<String> facts = OrderFacts.of(orders, LocalDate.now(clock));
        String query = SearchQueries.build(input.title(), input.content(),
                orders.stream().map(OrderDto::status).toList());                                 // 3
        trace.next("search");                                                                     // step09: order 단계 끝

        float[] vector = retriever.embed(query);                                                  // 4 (트랜잭션 밖, 임베딩 1번)
        List<SearchHit> best = retriever.vectorSearch(vector, List.of(AccessRoles.AGENT), 1);     // 관련성 문턱
        double bestSimilarity = best.isEmpty() ? -1 : best.getFirst().score();
        List<SearchHit> hits = bestSimilarity >= guardrails.minSimilarity()
                ? retriever.hybridSearch(query, vector, List.of(AccessRoles.AGENT), DOCUMENT_K)
                : List.of();
        List<String> internalRefs = AccessRoles.ADMIN.equals(userRole)
                ? retriever.hybridSearch(query, vector, List.of(AccessRoles.ADMIN), INTERNAL_K).stream()
                        .map(h -> h.title() + " > " + h.section()).distinct().toList()
                : List.of();
        // step09: 검색어는 문의 본문으로 만든다(가렸어도 본문) → INFO 에서 빼고 DEBUG 로만 (로그에 본문 금지)
        log.info("draft context ticket={} orderRelated={} bestSimilarity={} hits={} internalRefs={}",
                ticketId, !orders.isEmpty(), "%.3f".formatted(bestSimilarity), hits.size(), internalRefs.size());
        log.debug("draft context ticket={} query=\"{}\"", ticketId, query);
        return new Context(ticket, input, facts, query, bestSimilarity, hits, internalRefs);
    }

    private static LlmRequest request(Long ticketId, Context ctx) {
        String user = DraftPrompts.user(ctx.hits(), ctx.orderFacts(), ctx.input().title(), ctx.input().content());
        // 실제로 LLM 에 가는 문의 부분 (가린 뒤). 운영에서는 DEBUG 도 끈다 — 확인할 때만 logging.level 로 켠다
        log.debug("draft prompt ticket={} ticket-part=\"{}\"", ticketId,
                user.substring(user.indexOf("<ticket>")).replace("\n", "\\n"));
        return new LlmRequest(DraftPrompts.SYSTEM_V2, user);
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

    /**
     * LLM 을 부르지 않은 응답. model 은 null 이 아니라 "" (step07 에서는 null 이었다 → Node/Python 과 맞춤, 화면·평가 실행기가 한 가지만 보면 되게).
     * 출력 검사할 LLM 글이 없으니 violations 는 비고, needsReview 는 인젝션 의심 여부만 따른다.
     */
    private static AssistantDto.DraftResponse notFound(Long ticketId, Context ctx) {
        log.warn("draft not_found ticket={} bestSimilarity={} (LLM 호출 안 함)",
                ticketId, "%.3f".formatted(ctx.bestSimilarity()));
        return new AssistantDto.DraftResponse(ticketId, DraftPrompts.NOT_FOUND, "", 0, 0,
                ctx.orderFacts(), ctx.searchQuery(), List.of(), ctx.internalRefs(),
                ctx.input().injectionSuspected(), List.of(), ctx.input().piiMasked(), ctx.input().injectionSuspected());
    }

    private AssistantDto.DraftResponse toResponse(Long ticketId, LlmResult result, Context ctx) {
        // 8. 출력 가드레일: 연락처는 "이번에 LLM 에 넣어 준 문서" 에 있는 것만 허용
        List<Violation> violations = guardrails.output(result.text(), ctx.hits().stream().map(SearchHit::content).toList());
        for (Violation v : violations) {   // 규칙별 한 줄. step09: 지표 guardrail_violations_total{rule} 은 DraftMonitor 가
            log.warn("guardrail violation rule={} ticket={}", v.rule(), ticketId);
            log.debug("guardrail violation rule={} ticket={} evidence=\"{}\"", v.rule(), ticketId, v.evidence());   // 초안 일부 → DEBUG
        }
        boolean needsReview = !violations.isEmpty() || ctx.input().injectionSuspected();
        return new AssistantDto.DraftResponse(
                ticketId,
                result.text(),
                result.model(),
                result.inputTokens(),
                result.outputTokens(),
                ctx.orderFacts(),
                ctx.searchQuery(),
                sources(ctx.hits()),
                ctx.internalRefs(),
                needsReview,
                violations,
                ctx.input().piiMasked(),
                ctx.input().injectionSuspected()
        );
    }
}
