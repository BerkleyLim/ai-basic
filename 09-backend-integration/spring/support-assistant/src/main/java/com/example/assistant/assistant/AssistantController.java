package com.example.assistant.assistant;

import com.example.assistant.ai.LlmServerException;
import com.example.assistant.ai.LlmUnavailableException;
import com.example.assistant.assistant.classify.ClassificationDto;
import com.example.assistant.assistant.classify.ClassificationService;
import com.example.assistant.common.AiResponseException;
import com.example.assistant.common.NotFoundException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** AI 기능 API. 기존 TicketController 는 건드리지 않고 옆에 붙인다. */
@Slf4j
@RestController
@RequestMapping("/assistant")
@RequiredArgsConstructor
public class AssistantController {

    /** 스트리밍은 요청 하나가 수십 초 스레드를 잡는다 → Java 21 가상 스레드로 (스레드 풀 고갈 방지) */
    private static final ExecutorService STREAM_EXECUTOR = Executors.newVirtualThreadPerTaskExecutor();
    private static final long STREAM_TIMEOUT_MS = 180_000;   // LLM 생성 타임아웃(120s)보다 길게

    private final AssistantService assistantService;
    private final ClassificationService classificationService;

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

    /** step01: 상담원 화면의 "답변 초안 만들기" 버튼 (한 번에) */
    @PostMapping("/tickets/{ticketId}/draft")
    public AssistantDto.DraftResponse draft(@PathVariable Long ticketId) {
        return assistantService.draft(ticketId);
    }

    /**
     * step02: 같은 기능을 스트리밍(SSE)으로. 글자가 생기는 대로 화면에 흘린다.
     *   event: token  data: 글자 조각        (여러 번)
     *   event: done   data: {"model":..., "inputTokens":..., "outputTokens":...}
     *   event: error  data: {"message": "..."} (실패 시. 이미 200 으로 응답을 시작했으므로 HTTP 상태 대신 이벤트로 알린다)
     */
    @PostMapping(value = "/tickets/{ticketId}/draft/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter streamDraft(@PathVariable Long ticketId) {
        SseEmitter emitter = new SseEmitter(STREAM_TIMEOUT_MS);
        STREAM_EXECUTOR.execute(() -> {
            try {
                AssistantDto.DraftResponse result = assistantService.streamDraft(ticketId, token -> send(emitter, "token", SseText.encode(token)));
                send(emitter, "done", Map.of("model", result.model(), "inputTokens", result.inputTokens(),
                        "outputTokens", result.outputTokens()));
                emitter.complete();
            } catch (ClientGoneException e) {
                // 사용자가 화면을 닫거나 취소함 → 더 보낼 곳이 없다 (LLM 생성은 이미 끝났거나 끝까지 간다: 운영상 낭비 → 07 지표로 볼 것)
                log.info("stream client disconnected ticket={}", ticketId);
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
