package com.example.assistant.assistant;

import com.example.assistant.order.OrderStatus;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step07: 검색어 = 문의 + 주문 상태 (DESIGN 4, 08 build_search_query) */
class SearchQueriesTest {

    @Test
    void 주문_관련이면_상태_힌트를_정렬해서_붙인다() {
        String q = SearchQueries.build("환불 문의", "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?",
                List.of(OrderStatus.DELAYED, OrderStatus.DELIVERED));

        assertThat(q).isEqualTo("환불 문의 주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요? "
                + "반품 환불 교환 배송 지연 출고 지연 취소");   // Python sorted({...}) 와 같은 순서
    }

    @Test
    void 같은_상태가_여러_번이어도_한_번만_출고_전은_힌트_없음() {
        assertThat(SearchQueries.build("배송 문의", "택배가 안 와요",
                List.of(OrderStatus.SHIPPING, OrderStatus.SHIPPING, OrderStatus.PREPARING)))
                .isEqualTo("배송 문의 택배가 안 와요 배송 기간 송장 조회");
        assertThat(SearchQueries.build("배송 문의", "택배가 안 와요", List.of(OrderStatus.PREPARING)))
                .isEqualTo("배송 문의 택배가 안 와요");
    }

    @Test
    void 주문_관련이_아니면_문의_그대로_주문이_있어도() {
        assertThat(SearchQueries.isOrderRelated("로그인 오류", "비밀번호를 변경한 뒤로 로그인이 안 됩니다.")).isFalse();
        assertThat(SearchQueries.build("로그인 오류", "비밀번호를 변경한 뒤로 로그인이 안 됩니다.", List.of(OrderStatus.DELAYED)))
                .isEqualTo("로그인 오류 비밀번호를 변경한 뒤로 로그인이 안 됩니다.");
    }
}
