package com.example.assistant.assistant;

import com.example.assistant.order.OrderStatus;

import java.util.Collection;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;

/**
 * 문의 → 문서 검색어 (step07, 순수 함수). 원본: 08-integration/service/support_service.py 의 build_search_query
 *
 * DESIGN 4 "검색어 = 문의 + 주문 상태": "상품을 못 받았어요" 만으로 검색하면 배송 지연인지 배송 완료인지 모른다.
 * 주문 상태에 맞는 단어(배송 지연 → "출고 지연 취소")를 덧붙여야 맞는 규정 조각이 올라온다.
 * 단, <b>주문 관련 문의일 때만</b> — 처음엔 무조건 붙였다가 로그인 문의에 배송 문서가 섞였다 (08 통합 테스트에서 발견).
 */
public final class SearchQueries {

    /** 주문 관련 문의인지 (step04 의 판정 그대로. 08 통합에서 발견: 로그인 문의에 주문 정보를 넣으면 엉뚱한 안내가 섞인다) */
    static final List<String> ORDER_WORDS = List.of("주문", "배송", "상품", "환불", "반품", "교환", "택배", "받았", "못 받", "안 와", "도착");

    /** 주문 상태 → 검색어에 덧붙일 단어. PREPARING(출고 전)은 없음 (08 STATUS_HINTS 와 같게) */
    static final Map<OrderStatus, String> STATUS_HINTS = new EnumMap<>(Map.of(
            OrderStatus.DELAYED, "배송 지연 출고 지연 취소",
            OrderStatus.SHIPPING, "배송 기간 송장 조회",
            OrderStatus.DELIVERED, "반품 환불 교환"));

    private SearchQueries() {
    }

    public static boolean isOrderRelated(String title, String content) {
        String text = title + " " + content;
        return ORDER_WORDS.stream().anyMatch(text::contains);
    }

    /**
     * 주문 관련이 아니면 "제목 내용" 그대로. 주문 관련이면 뒤에 상태 힌트를 붙인다 (중복 제거 + 정렬 → 결과가 매번 같게).
     * 예: 배송 지연 + 배송 완료 주문 → "환불 문의 주문한 지... 반품 환불 교환 배송 지연 출고 지연 취소"
     */
    public static String build(String title, String content, Collection<OrderStatus> orderStatuses) {
        String text = title + " " + content;
        if (!isOrderRelated(title, content)) return text;
        TreeSet<String> hints = new TreeSet<>();   // Python sorted(set) 과 같은 순서 (한글 코드 포인트 순)
        orderStatuses.stream().map(STATUS_HINTS::get).filter(Objects::nonNull).forEach(hints::add);
        return hints.isEmpty() ? text : text + " " + String.join(" ", hints);
    }
}
