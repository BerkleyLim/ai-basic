package com.example.assistant.assistant;

import com.example.assistant.ai.AiProperties;
import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.example.assistant.assistant.classify.ClassificationDto;
import com.example.assistant.assistant.classify.ClassificationService;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.common.NotFoundException;
import com.example.assistant.rag.RagProperties;
import com.example.assistant.rag.search.AccessRoles;
import com.example.assistant.rag.search.SearchUnavailableException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** AI 기능 API. 기존 TicketController 는 건드리지 않고 옆에 붙인다. */
@Slf4j
@RestController
@RequestMapping("/assistant")
public class AssistantController {

    /** 스트리밍은 요청 하나가 수십 초 스레드를 잡는다 → Java 21 가상 스레드로 (스레드 풀 고갈 방지) */
    private static final ExecutorService STREAM_EXECUTOR = Executors.newVirtualThreadPerTaskExecutor();
    /** 설정을 못 읽을 때(비교용 provider 설정만 있는 경우 등) 쓰는 기본값 = step02~07 의 고정값 */
    private static final Duration FALLBACK_STREAM_TIMEOUT = Duration.ofSeconds(180);
    /** 생성 타임아웃은 "응답 헤더까지" 시간이라 본문(토큰)이 흘러나오는 시간은 따로 필요하다 → 여유분 */
    static final Duration STREAM_MARGIN = Duration.ofSeconds(60);

    private final AssistantService assistantService;
    private final ClassificationService classificationService;
    private final long streamTimeoutMs;

    public AssistantController(AssistantService assistantService, ClassificationService classificationService,
                               ObjectProvider<AiProperties> aiProperties, ObjectProvider<RagProperties> ragProperties) {
        // ObjectProvider: 설정 Bean 이 없는 테스트 슬라이스(@WebMvcTest)에서도 뜨게 → 없으면 기본값 180s
        this.assistantService = assistantService;
        this.classificationService = classificationService;
        this.streamTimeoutMs = streamTimeout(aiProperties.getIfAvailable(), ragProperties.getIfAvailable()).toMillis();
        log.info("draft stream timeout={}s", streamTimeoutMs / 1000);
    }

    /**
     * step08: SseEmitter 타임아웃을 설정에서 계산한다. step07 까지는 180s 고정이라, 부하 때문에 생성 타임아웃을 900s 로 늘려
     * 실행해도 스트림은 180s 에 서버가 먼저 끊었다 (생성 타임아웃과 따로 놀았다).
     *   = 질문 임베딩 타임아웃 (검색) + LLM 생성 타임아웃 + 여유분 60s
     */
    static Duration streamTimeout(AiProperties ai, RagProperties rag) {
        if (ai == null || ai.local() == null || ai.local().timeout() == null) return FALLBACK_STREAM_TIMEOUT;
        Duration embedding = rag != null && rag.embedding() != null && rag.embedding().timeout() != null
                ? rag.embedding().timeout() : Duration.ZERO;
        return embedding.plus(ai.local().timeout()).plus(STREAM_MARGIN);
    }

    /** step03: 문의 자동 분류 (카테고리·긴급도·근거) → 저장 */
    @PostMapping("/tickets/{ticketId}/classify")
    public ClassificationDto classify(@PathVariable Long ticketId) {
        return classificationService.classify(ticketId);
    }

    /** step03: 저장된 분류 결과 조회 (LLM 안 부름) */
    @GetMapping("/tickets/{ticketId}/classification")
    public ClassificationDto classification(@PathVariable Long ticketId) {
        return classificationService.get(ticketId);
    }

    /**
     * step01: 상담원 화면의 "답변 초안 만들기" 버튼 (한 번에).
     * step07: X-User-Role: admin 이면 내부 참고(internalRefs)를 같이 준다 — 로그인이 없는 연습용 자리표시자 (AccessRoles 주석)
     */
    @PostMapping("/tickets/{ticketId}/draft")
    public AssistantDto.DraftResponse draft(@PathVariable Long ticketId,
                                            @RequestHeader(value = AccessRoles.HEADER, required = false) String role) {
        return assistantService.draft(ticketId, AccessRoles.parse(role));
    }

    /**
     * step02: 같은 기능을 스트리밍(SSE)으로. 글자가 생기는 대로 화면에 흘린다.
     *   event: token  data: 글자 조각        (여러 번)
     *   event: done   data: {"model", "inputTokens", "outputTokens", "orderFacts", "searchQuery", "sources", "internalRefs",
     *                         "needsReview", "violations", "piiMasked", "injectionSuspected"} (DraftResponse 에서 draft·ticketId 뺀 것, 세 언어 같은 이름)
     *                 step08: 출력 검사는 토큰을 다 보낸 뒤 전체 텍스트로 → 결과는 done 에
     *   event: error  data: {"message": "...", "stage": "search"?} (실패 시. 이미 200 으로 응답을 시작했으므로 HTTP 상태 대신 이벤트로 알린다)
     *
     * 역할 헤더 값은 스트림을 열기 전에 검증(400). 문의 없음·검색 실패 등은 error 이벤트로 (step02 와 같음).
     */
    @PostMapping(value = "/tickets/{ticketId}/draft/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter streamDraft(@PathVariable Long ticketId,
                                  @RequestHeader(value = AccessRoles.HEADER, required = false) String role) {
        String userRole = AccessRoles.parse(role);   // 잘못된 값이면 스트림을 열기 전에 400
        SseEmitter emitter = new SseEmitter(streamTimeoutMs);
        STREAM_EXECUTOR.execute(() -> {
            try {
                AssistantDto.DraftResponse result = assistantService.streamDraft(ticketId, userRole, token -> send(emitter, "token", token));
                send(emitter, "done", doneEvent(result));
                emitter.complete();
            } catch (ClientGoneException e) {
                // 사용자가 화면을 닫거나 취소함 → 더 보낼 곳이 없다 (LLM 생성은 이미 끝났거나 끝까지 간다: 운영상 낭비 → 07 지표로 볼 것)
                log.info("stream client disconnected ticket={}", ticketId);
            } catch (SearchUnavailableException e) {
                log.warn("stream failed ticket={} stage=search error={}", ticketId, e.getMessage());
                sendQuietly(emitter, "error", Map.of("message", "문서 검색을 할 수 없습니다. 잠시 후 다시 시도해주세요.", "stage", "search"));
                emitter.complete();
            } catch (NotFoundException | LlmUnavailableException | LlmServerException | AiResponseException e) {
                log.warn("stream failed ticket={} error={}", ticketId, e.getMessage());
                sendQuietly(emitter, "error", Map.of("message", userMessage(e)));
                emitter.complete();
            } catch (Exception e) {
                log.error("stream failed ticket={}", ticketId, e);
                sendQuietly(emitter, "error", Map.of("message", "초안 생성 중 오류가 발생했습니다."));
                emitter.complete();
            }
        });
        return emitter;
    }

    /** done 이벤트 = DraftResponse 에서 ticketId·draft 를 뺀 것 (순서 유지). 모델 안 부름이면 model "" */
    static Map<String, Object> doneEvent(AssistantDto.DraftResponse result) {
        Map<String, Object> done = new LinkedHashMap<>();
        done.put("model", result.model());
        done.put("inputTokens", result.inputTokens());
        done.put("outputTokens", result.outputTokens());
        done.put("orderFacts", result.orderFacts());
        done.put("searchQuery", result.searchQuery());
        done.put("sources", result.sources());              // step07: 출처는 백엔드가 (검색 결과 그대로)
        done.put("internalRefs", result.internalRefs());
        done.put("needsReview", result.needsReview());      // step08: 가드레일 (전체 텍스트로 검사한 결과)
        done.put("violations", result.violations());
        done.put("piiMasked", result.piiMasked());
        done.put("injectionSuspected", result.injectionSuspected());
        return done;
    }

    private static String userMessage(Exception e) {
        if (e instanceof NotFoundException) return e.getMessage();
        if (e instanceof LlmUnavailableException) return "AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.";
        if (e instanceof LlmServerException) return "AI 서비스 오류입니다.";
        return e.getMessage();
    }

    private static void send(SseEmitter emitter, String event, Object data) {
        try {
            emitter.send(SseEmitter.event().name(event).data(data));
        } catch (IOException | IllegalStateException e) {
            throw new ClientGoneException(e);
        }
    }

    private static void sendQuietly(SseEmitter emitter, String event, Object data) {
        try {
            emitter.send(SseEmitter.event().name(event).data(data));
        } catch (IOException | IllegalStateException ignored) {
            // 연결이 이미 끊김
        }
    }

    /** 클라이언트 연결이 끊겼음을 알리는 내부 예외 */
    private static class ClientGoneException extends RuntimeException {
        ClientGoneException(Throwable cause) {
            super(cause);
        }
    }
}
