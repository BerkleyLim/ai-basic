package com.example.assistant.ops;

import com.anthropic.errors.AnthropicException;
import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.example.assistant.assistant.AssistantDto;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.rag.search.SearchUnavailableException;

import java.util.List;

/**
 * 초안 요청 하나의 결과 → 지표 라벨 llm_requests_total{outcome} (step09). 순수 함수 (spring/practice step09 의 실습 대상).
 * 원본: 08-integration/service/support_service.py 의 REQUESTS.labels(...) 부분.
 *
 *   ok           : LLM 초안, 가드레일 통과
 *   no_doc       : 관련 문서 없음 (검색 0건 · 관련성 문턱 미만) → LLM 안 부름 (model "")
 *   needs_review : LLM 초안이지만 출력 위반 또는 인젝션 의심 → 상담원 검토
 *   search_error : 질문 임베딩 · 검색 SQL 실패 (503 stage=search)
 *   llm_error    : LLM 연결 실패 · 시간 초과 · 서버 오류 · 거절/잘림
 *
 * 08 의 mcp_error 는 없다: 이 앱은 주문을 MCP 가 아니라 같은 앱의 Service 로 직접 조회한다 (step04 워크플로).
 *
 * <b>null = 세지 않는다</b>: 문의 없음(404) · 잘못된 요청(400) 은 사용자 오류이지 서비스 장애가 아니다.
 * 이걸 llm_requests 에 넣으면 "없는 문의 번호를 누가 계속 부르면" 오류율 알림이 울린다.
 * 분류 안 되는 예외(사용자가 스트림 중간에 화면을 닫음 등)도 null — 그건 http_server_requests 와 로그로 본다.
 */
public final class DraftOutcomes {

    /** 앱 기동 시 0 으로 미리 만들 라벨 전체 (DESIGN 6: 라벨이 처음 생길 때는 increase() 가 0 → 첫 장애에 알림이 안 울린다) */
    public static final List<String> ALL_OUTCOMES = List.of("ok", "no_doc", "needs_review", "search_error", "llm_error");

    private DraftOutcomes() {
    }

    /**
     * @param result 성공했으면 응답 (error 는 null)
     * @param error  실패했으면 예외 (result 는 null)
     * @return 라벨, 또는 세지 않을 요청이면 null
     */
    public static String outcomeOf(AssistantDto.DraftResponse result, Throwable error) {
        if (error != null) {
            if (error instanceof SearchUnavailableException) return "search_error";
            if (error instanceof LlmUnavailableException || error instanceof LlmServerException
                    || error instanceof AiResponseException || error instanceof AnthropicException) return "llm_error";
            return null;   // NotFoundException(404), BadRequestException(400), 클라이언트 끊김 등
        }
        if (result == null) return null;
        if (result.model() == null || result.model().isEmpty()) return "no_doc";   // LLM 을 부르지 않은 응답 (step08: model "")
        return result.needsReview() ? "needs_review" : "ok";
    }
}
