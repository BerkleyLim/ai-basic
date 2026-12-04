package com.example.assistant.common;

import com.anthropic.errors.AnthropicServiceException;
import com.anthropic.errors.RateLimitException;
import com.anthropic.errors.UnauthorizedException;
import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.example.assistant.rag.embedding.EmbeddingDimensionMismatchException;
import com.example.assistant.rag.embedding.EmbeddingServerException;
import com.example.assistant.rag.embedding.EmbeddingUnavailableException;
import com.example.assistant.rag.search.SearchUnavailableException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.util.List;
import java.util.Map;

@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(NotFoundException.class)
    public ProblemDetail handleNotFound(NotFoundException e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, e.getMessage());
    }

    @ExceptionHandler(BadRequestException.class)
    public ProblemDetail handleBadRequest(BadRequestException e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, e.getMessage());
    }

    // ---- 입력 검증 (step10 에서 세 언어 통일) ----
    // 화면을 붙여 보니 검증 오류만 세 언어 모양이 달랐다: Spring 은 @Valid 실패가 이 클래스를 안 거치고
    // Boot 기본 오류 JSON({timestamp, status, error, path} — detail 없음)이 나갔다 (DefaultHandlerExceptionResolver → /error).
    // Node(zod) 와 같은 모양으로: 400 Problem Details + detail "Invalid request content." + errors[{field, message}]

    /** @RequestBody @Valid 실패 (빈 고객 이름 등) */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleInvalid(MethodArgumentNotValidException e) {
        List<Map<String, String>> errors = e.getBindingResult().getFieldErrors().stream()
                .map(fe -> Map.of("field", fe.getField(), "message", String.valueOf(fe.getDefaultMessage())))
                .toList();
        ProblemDetail pd = ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, "Invalid request content.");
        pd.setProperty("errors", errors);
        return pd;
    }

    /** 본문이 JSON 이 아님 (Node 의 entity.parse.failed 와 같은 문구) */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ProblemDetail handleUnreadable(HttpMessageNotReadableException e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, "요청 본문이 올바른 JSON 이 아닙니다.");
    }

    /** 경로 변수 타입 변환 실패 (/tickets/abc) — Node parseId 와 같은 문구 */
    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ProblemDetail handleTypeMismatch(MethodArgumentTypeMismatchException e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST,
                e.getName() + " 는 양의 정수여야 합니다: " + e.getValue());
    }

    /** AI 응답을 쓸 수 없는 경우 (거절, 잘림 등) */
    @ExceptionHandler(AiResponseException.class)
    public ProblemDetail handleAi(AiResponseException e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.UNPROCESSABLE_CONTENT, e.getMessage());
    }

    // ---- 자체 LLM (step01b) ----

    /** LLM 서버 다운 / 타임아웃: 운영에서 가장 흔한 장애 → 503 */
    @ExceptionHandler(LlmUnavailableException.class)
    public ProblemDetail handleLlmUnavailable(LlmUnavailableException e) {
        log.error("{}", e.getMessage(), e);   // 메시지에 원인 구분(시간 초과 vs 연결 실패)과 볼 곳이 들어 있다
        return ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE, "AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.");
    }

    /** LLM 서버가 에러 응답 (모델 이름 틀림 등) → 502 */
    @ExceptionHandler(LlmServerException.class)
    public ProblemDetail handleLlmServer(LlmServerException e) {
        log.error("LLM 서버 오류 status={} body={}", e.statusCode(), e.getMessage(), e);
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_GATEWAY, "AI 서비스 오류입니다.");
    }

    // ---- 임베딩 (step06). stage=embedding 으로 "LLM 이 아니라 임베딩 단계" 임을 알린다 (DESIGN 5) ----

    /** 임베딩 서버 다운 / 시간 초과 → 503. 등록은 실패, DB 는 이전 버전 그대로 */
    @ExceptionHandler(EmbeddingUnavailableException.class)
    public ProblemDetail handleEmbeddingUnavailable(EmbeddingUnavailableException e) {
        log.error("{}", e.getMessage(), e);
        return withStage(ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE,
                "임베딩 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요."), "embedding");
    }

    /** 임베딩 서버가 에러 응답 (모델 이름 틀림 등) → 502 */
    @ExceptionHandler(EmbeddingServerException.class)
    public ProblemDetail handleEmbeddingServer(EmbeddingServerException e) {
        log.error("임베딩 서버 오류 status={} body={}", e.statusCode(), e.getMessage(), e);
        return withStage(ProblemDetail.forStatusAndDetail(HttpStatus.BAD_GATEWAY, "임베딩 서비스 오류입니다."), "embedding");
    }

    /** 응답 차원 ≠ 설정 (모델 교체 사고) → 우리 설정 문제라 500 */
    @ExceptionHandler(EmbeddingDimensionMismatchException.class)
    public ProblemDetail handleEmbeddingDimension(EmbeddingDimensionMismatchException e) {
        log.error("{}", e.getMessage());
        return withStage(ProblemDetail.forStatusAndDetail(HttpStatus.INTERNAL_SERVER_ERROR, "임베딩 설정 오류입니다."), "embedding");
    }

    // ---- 문서 검색 (step07). 초안 만들기 중 질문 임베딩·검색 SQL 실패 → stage=search (08 의 search_error) ----

    /** 검색 단계 실패 → 503. LLM 은 부르지 않았다. 원인(임베딩 서버 다운 / DB)은 로그의 cause 로 */
    @ExceptionHandler(SearchUnavailableException.class)
    public ProblemDetail handleSearchUnavailable(SearchUnavailableException e) {
        log.error("{}", e.getMessage(), e);
        return withStage(ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE,
                "문서 검색을 할 수 없습니다. 잠시 후 다시 시도해주세요."), "search");
    }

    // ---- DB (step10 후속). 운영 중 DB 장애 → 503 + stage=db (세 언어 같은 모양) ----
    // 실측: 전에는 Boot 기본 오류 JSON(500)이 **36초 뒤에** 나갔다 (Hikari connection-timeout 기본 30초 → 5초로 줄임).
    // 500 = 우리 코드 버그, 503 = 의존성이 잠깐 없음 → 화면·LB·재시도 정책이 둘을 구분한다.

    /**
     * 커넥션을 못 얻음. @Transactional 메서드는 트랜잭션 시작에서 CannotCreateTransactionException,
     * 트랜잭션 밖 조회는 CannotGetJdbcConnectionException 등 DataAccessResourceFailureException 계열로 온다.
     * (SQL 문법·제약 위반은 이 계열이 아니라서 그대로 500)
     */
    @ExceptionHandler({CannotCreateTransactionException.class, DataAccessResourceFailureException.class})
    public ProblemDetail handleDbUnavailable(Exception e) {
        log.error("DB 연결 실패: {} (DB 컨테이너·네트워크 확인)", e.getMessage());   // 스택은 생략: 장애 중 로그 폭주 방지
        return withStage(ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE,
                "DB 에 연결할 수 없습니다. 잠시 후 다시 시도해주세요."), "db");
    }

    private static ProblemDetail withStage(ProblemDetail pd, String stage) {
        pd.setProperty("stage", stage);
        return pd;
    }

    // ---- Claude API 에러 (ai.provider=anthropic, 구체적인 것부터: 401 → 429 → 나머지) ----

    /** API 키 없음/틀림: 우리 서버 설정 문제 */
    @ExceptionHandler(UnauthorizedException.class)
    public ProblemDetail handleAiAuth(UnauthorizedException e) {
        log.error("LLM API 인증 실패. ANTHROPIC_API_KEY 를 확인하세요.", e);
        return ProblemDetail.forStatusAndDetail(HttpStatus.INTERNAL_SERVER_ERROR, "AI 서비스 설정 오류입니다.");
    }

    /** 호출량 초과: SDK 가 자동 재시도(기본 2회)한 뒤에도 실패한 경우 */
    @ExceptionHandler(RateLimitException.class)
    public ProblemDetail handleAiRateLimit(RateLimitException e) {
        log.warn("LLM API rate limit", e);
        return ProblemDetail.forStatusAndDetail(HttpStatus.TOO_MANY_REQUESTS, "AI 요청이 많습니다. 잠시 후 다시 시도해주세요.");
    }

    /** 그 밖의 LLM API 에러 (5xx 등): 외부 서비스 장애 → 502 */
    @ExceptionHandler(AnthropicServiceException.class)
    public ProblemDetail handleAiService(AnthropicServiceException e) {
        log.error("LLM API 오류 status={}", e.statusCode(), e);
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_GATEWAY, "AI 서비스 오류입니다.");
    }
}
