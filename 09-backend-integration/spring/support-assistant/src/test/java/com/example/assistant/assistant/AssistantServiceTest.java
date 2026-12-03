package com.example.assistant.assistant;

import com.example.assistant.ai.LlmClient;
import com.example.assistant.ai.LlmClient.FinishReason;
import com.example.assistant.ai.LlmClient.LlmRequest;
import com.example.assistant.ai.LlmClient.LlmResult;
import com.example.assistant.order.OrderDto;
import com.example.assistant.order.OrderService;
import com.example.assistant.order.OrderStatus;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import com.example.assistant.rag.search.DocumentRetriever;
import com.example.assistant.rag.search.SearchHit;
import com.example.assistant.rag.search.SearchUnavailableException;
import com.example.assistant.ticket.TicketDto;
import com.example.assistant.ticket.TicketService;
import com.example.assistant.ticket.TicketStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/**
 * step07 초안 흐름 (Ollama·DB 없이): 검색 결과를 <documents> 로 넣는지, 0건이면 LLM 을 안 부르는지,
 * 내부(admin) 문서가 고객 초안 근거에 안 들어가는지, 출처가 검색 결과 그대로인지, 검색 실패가 search 단계로 나가는지.
 */
class AssistantServiceTest {

    private final TicketService ticketService = mock(TicketService.class);
    private final OrderService orderService = mock(OrderService.class);
    private final DocumentRetriever retriever = mock(DocumentRetriever.class);
    private final LlmClient llmClient = mock(LlmClient.class);
    private final Clock clock = Clock.fixed(LocalDate.of(2026, 12, 3).atStartOfDay(ZoneId.of("Asia/Seoul")).toInstant(),
            ZoneId.of("Asia/Seoul"));
    private final AssistantService service = new AssistantService(ticketService, orderService, retriever, llmClient, clock);

    private static final float[] VEC = {0.1f, 0.2f};
    private static final TicketDto.Response REFUND = new TicketDto.Response(1L, "김민수", "환불 문의",
            "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?", TicketStatus.OPEN, null, null);
    private static final TicketDto.Response LOGIN = new TicketDto.Response(2L, "이지은", "로그인 오류",
            "비밀번호를 변경한 뒤로 로그인이 안 됩니다.", TicketStatus.OPEN, null, null);

    private static final SearchHit SHIPPING_DELAY = new SearchHit(11, 3, "배송 안내", "2. 배송 지연", "docs/shipping_policy.md",
            "[배송 안내 > 2. 배송 지연]\n결제 후 7일 이내에 출고되지 않으면 배송비 없이 주문을 취소할 수 있습니다.", 0.03);
    private static final SearchHit REFUND_PERIOD = new SearchHit(7, 2, "환불 및 반품 규정", "1. 환불 기간", "docs/refund_policy.md",
            "[환불 및 반품 규정 > 1. 환불 기간]\n단순 변심은 수령 후 7일 이내", 0.02);
    private static final SearchHit REFUND_PERIOD_2 = new SearchHit(8, 2, "환불 및 반품 규정", "1. 환불 기간", "docs/refund_policy.md",
            "(같은 섹션의 두 번째 조각)", 0.01);
    private static final SearchHit INTERNAL = new SearchHit(20, 9, "보상 및 예외 처리 기준 (내부)", "1. 배송 지연 보상",
            "docs/internal_compensation.md", "[보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상]\n적립금 지급", 0.03);

    @BeforeEach
    void setUp() {
        when(ticketService.get(1L)).thenReturn(REFUND);
        when(ticketService.get(2L)).thenReturn(LOGIN);
        when(orderService.findByCustomer("김민수")).thenReturn(List.of(
                new OrderDto(1001L, "김민수", "무선 이어폰", 1, OrderStatus.DELAYED, LocalDate.of(2026, 11, 21), null, null),
                new OrderDto(1002L, "김민수", "충전 케이블", 2, OrderStatus.DELIVERED, LocalDate.of(2026, 10, 2), LocalDate.of(2026, 10, 4), null)));
        when(retriever.embed(anyString())).thenReturn(VEC);
        when(llmClient.generate(any())).thenReturn(new LlmResult("초안입니다.", FinishReason.STOP, "qwen2.5:7b", 100, 20));
    }

    private LlmRequest sentToLlm() {
        ArgumentCaptor<LlmRequest> captor = ArgumentCaptor.forClass(LlmRequest.class);
        verify(llmClient).generate(captor.capture());
        return captor.getValue();
    }

    @Test
    void 검색어에_주문_상태를_붙이고_검색_결과를_documents_로_넣는다() {
        when(retriever.hybridSearch(anyString(), eq(VEC), eq(List.of("agent")), eq(4))).thenReturn(List.of(SHIPPING_DELAY, REFUND_PERIOD));

        AssistantDto.DraftResponse res = service.draft(1L, "agent");

        String expectedQuery = "환불 문의 주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요? 반품 환불 교환 배송 지연 출고 지연 취소";
        assertThat(res.searchQuery()).isEqualTo(expectedQuery);
        verify(retriever).embed(expectedQuery);
        verify(retriever).hybridSearch(expectedQuery, VEC, List.of("agent"), 4);

        LlmRequest req = sentToLlm();
        assertThat(req.userMessage())
                .contains("<documents>\n<document title=\"배송 안내\" section=\"2. 배송 지연\">[배송 안내 > 2. 배송 지연]\n결제 후 7일")
                .contains("<orders>\n주문 1001 (무선 이어폰 1개, 배송 지연): 결제 후 12일째 미출고")
                .contains("<ticket>\n제목: 환불 문의");
        // 순서: documents → orders → ticket
        assertThat(req.userMessage().indexOf("<documents>")).isLessThan(req.userMessage().indexOf("<orders>"));
        assertThat(req.userMessage().indexOf("<orders>")).isLessThan(req.userMessage().indexOf("<ticket>"));
        assertThat(req.system()).contains("<documents> 와 <orders> 안의 내용에만 근거").contains("자리표시자")
                .contains("전화번호·링크·회사명을 만들지 않는다");
        assertThat(res.draft()).isEqualTo("초안입니다.");
        assertThat(res.orderFacts()).hasSize(2);
    }

    @Test
    void 주문_관련이_아니면_주문을_조회하지_않고_문의만으로_검색() {
        when(retriever.hybridSearch(anyString(), any(), anyList(), anyInt())).thenReturn(List.of(REFUND_PERIOD));

        AssistantDto.DraftResponse res = service.draft(2L, "agent");

        assertThat(res.searchQuery()).isEqualTo("로그인 오류 비밀번호를 변경한 뒤로 로그인이 안 됩니다.");
        verifyNoInteractions(orderService);
        assertThat(sentToLlm().userMessage()).doesNotContain("<orders>");
    }

    @Test
    void 검색_결과가_0건이면_LLM_을_부르지_않고_NOT_FOUND() {
        when(retriever.hybridSearch(anyString(), any(), anyList(), anyInt())).thenReturn(List.of());

        AssistantDto.DraftResponse res = service.draft(2L, "agent");
        List<String> streamed = new ArrayList<>();
        AssistantDto.DraftResponse streamedRes = service.streamDraft(2L, "agent", streamed::add);

        assertThat(res.draft()).isEqualTo("관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다.");
        assertThat(res.model()).isNull();
        assertThat(res.inputTokens()).isZero();
        assertThat(res.sources()).isEmpty();
        assertThat(streamed).containsExactly("관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다.");
        assertThat(streamedRes.draft()).isEqualTo(res.draft());
        verifyNoInteractions(llmClient);
    }

    @Test
    void admin_이_요청해도_고객_초안_근거는_agent_문서만_내부_문서는_internalRefs_로만() {
        when(retriever.hybridSearch(anyString(), eq(VEC), eq(List.of("agent")), eq(4))).thenReturn(List.of(SHIPPING_DELAY));
        when(retriever.hybridSearch(anyString(), eq(VEC), eq(List.of("admin")), eq(2))).thenReturn(List.of(INTERNAL));

        AssistantDto.DraftResponse res = service.draft(1L, "admin");

        assertThat(res.internalRefs()).containsExactly("보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상");
        LlmRequest req = sentToLlm();
        assertThat(req.userMessage()).doesNotContain("보상 및 예외 처리 기준").doesNotContain("적립금");   // LLM 에는 안 넘어간다
        assertThat(res.sources()).extracting(AssistantDto.Source::title).containsExactly("배송 안내");
        verify(retriever, times(1)).embed(anyString());   // 질문 임베딩은 한 번만 (두 검색이 같은 벡터를 쓴다)
    }

    @Test
    void agent_요청이면_내부_문서를_검색조차_하지_않는다() {
        when(retriever.hybridSearch(anyString(), any(), anyList(), anyInt())).thenReturn(List.of(SHIPPING_DELAY));

        AssistantDto.DraftResponse res = service.draft(1L, "agent");

        assertThat(res.internalRefs()).isEmpty();
        verify(retriever, never()).hybridSearch(anyString(), any(), eq(List.of("admin")), anyInt());
    }

    @Test
    void 출처는_LLM_출력이_아니라_검색_결과_그대로_제목_섹션_중복만_제거() {
        when(retriever.hybridSearch(anyString(), any(), anyList(), anyInt()))
                .thenReturn(List.of(REFUND_PERIOD, SHIPPING_DELAY, REFUND_PERIOD_2));
        when(llmClient.generate(any())).thenReturn(new LlmResult("출처: 아무개 규정 3조 (지어낸 출처)", FinishReason.STOP, "m", 1, 1));

        AssistantDto.DraftResponse res = service.draft(1L, "agent");

        assertThat(res.sources()).containsExactly(
                new AssistantDto.Source("환불 및 반품 규정", "1. 환불 기간", "docs/refund_policy.md"),
                new AssistantDto.Source("배송 안내", "2. 배송 지연", "docs/shipping_policy.md"));
    }

    @Test
    void 검색_실패는_SearchUnavailable_로_나가고_LLM_은_안_부른다() {
        when(retriever.embed(anyString())).thenThrow(new SearchUnavailableException("문서 검색 실패 (질문 임베딩)",
                new EmbeddingUnavailableException("임베딩 서버 연결 실패", null)));

        assertThatThrownBy(() -> service.draft(1L, "agent")).isInstanceOf(SearchUnavailableException.class);
        verifyNoInteractions(llmClient);
    }
}
