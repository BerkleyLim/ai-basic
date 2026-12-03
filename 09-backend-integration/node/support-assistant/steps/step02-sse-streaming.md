# Step 02 (Node). 초안 스트리밍 (SSE)

> 목표: "답변 초안 만들기" 를 누르면 **글자가 생기는 대로** 화면에 흘러나오게 한다. 자체 LLM 은 느려서(한 건 수십 초~수 분) 이게 체감 품질을 좌우한다.
> 선행: [step01](step01-llm-draft.md), Python [`01-llm-api/02_stream.py`](../../../../01-llm-api/02_stream.py), [07 LLMOps 의 TTFT](../../../../07-llmops/README.md#성능-지표-꼭-외울-것)
> 같은 내용 Spring 판: [step02](../../../spring/support-assistant/steps/step02-sse-streaming.md) (default 메서드, 가상 스레드, TTFT)
> 실습: [연습장(`node/practice`) step02](../../practice/README.md) (SSE 한 줄 해석기, 테스트 6개)

> 📌 노트 인용 — [전체 아키텍처](../../../../docs/notes/rag-support-assistant.md#전체-아키텍처) 3번
>
> **초안을 보여줄 때**: 상담원이 화면에서 초안과 출처를 검토하고 수정 뒤 발송.
>
> → 상담원이 수십 초 동안 빈 화면을 보지 않게, 첫 글자부터 보여 준다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] -- "POST .../draft/stream<br/>(text/event-stream)" --> R["assistantRouter<br/>openSse · sendEvent"]
    R -- "AbortSignal<br/>(연결 끊김 → 취소)" --> S["AssistantService.streamDraft"]
    S --> T["TicketService.get"]
    S --> H{{"streamOrOnce(llmClient)"}}
    H --> O["OpenAiCompatibleLlmClient.stream<br/>ReadableStream + TextDecoder"]
    O -- "stream=true<br/>include_usage" --> OL["Ollama / vLLM"]
    O --> P["SseChunkParser<br/>data: 한 줄 해석"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class R,S,H,O,P done
```

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class LlmClient {
        <<interface>>
        +generate(req) Promise~LlmResult~
        +stream?(req, onToken, signal) Promise~LlmResult~
    }
    class streamOrOnce {
        <<function>>
        stream 없으면 generate 후 한 조각  (= Java default 메서드)
    }
    class OpenAiCompatibleLlmClient {
        +stream()  줄 자르기, TTFT 로그
    }
    class SseChunkParser {
        +parse(line) Chunk | null
    }
    class sse_ts {
        openSse(res)  헤더 + flushHeaders
        sendEvent(res, event, data)  여러 줄 data
    }
    class assistantRouter {
        POST /tickets/:id/draft/stream
        res.on('close') → AbortController.abort()
    }
    LlmClient <|.. OpenAiCompatibleLlmClient
    OpenAiCompatibleLlmClient --> SseChunkParser
    streamOrOnce --> LlmClient
    assistantRouter --> sse_ts
    assistantRouter --> AssistantService
    AssistantService --> streamOrOnce
```

## 흐름 (SSE 이벤트) — Spring 과 같은 계약

```
POST /assistant/tickets/1/draft/stream

event: token
data: 안녕하세요                       ← 글자 조각 (수백 번)

event: done
data: {"model":"qwen2.5:7b","inputTokens":…,"outputTokens":…}
```

이미 200 으로 응답을 시작했으므로 실패는 **HTTP 상태 대신 `event: error`**:

```
event: error
data: {"message":"문의를 찾을 수 없습니다. id=999"}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `src/ai/llmClient.ts` | 선택 메서드 `stream?()` + `streamOrOnce()` | `default LlmResult stream(...)` |
| `src/ai/local/sseChunkParser.ts` | `data: {...}` / `data: [DONE]` 한 줄 해석 (순수 함수) | `SseChunkParser.java` |
| `src/ai/local/openAiCompatibleLlmClient.ts` | `stream()`: `stream: true`, `stream_options.include_usage`, 줄 자르기, TTFT 로그, 취소 | `stream()` (JDK `HttpClient.ofLines()`) |
| `src/assistant/sse.ts` | SSE 헤더, 이벤트 쓰기 (여러 줄 data) | `SseEmitter` |
| `src/assistant/assistantService.ts` | `streamDraft(ticketId, onToken, signal)` | `streamDraft` |
| `src/assistant/assistantRouter.ts` | `POST .../draft/stream`, token/done/error, 연결 끊김 → abort | `AssistantController.streamDraft` |
| `test/sseChunkParser.test.ts` | 파서 4개 (Spring 과 같은 케이스) | `SseChunkParserTest` |
| `test/openAiCompatibleLlmClient.test.ts` | 조각이 줄·한글 중간에서 잘려도 OK, 멈추면 503, abort → 취소 | |

## 핵심 포인트

### 1. 가상 스레드가 필요 없다 — 이벤트 루프

Spring 은 요청 하나가 수십 초 스레드를 잡지 않게 **가상 스레드**로 넘겼다. Node 는 처음부터 스레드 하나가 `await` 마다 다른 일을 한다. `await reader.read()` 에서 다음 조각을 기다리는 동안 다른 요청을 처리하므로 별도 실행기(executor)가 없다. 대신 **CPU 를 오래 잡는 코드는 금물** — 조각마다 하는 일(파싱·`res.write`)은 아주 짧게.

### 2. 네트워크 조각 ≠ 줄 ≠ 글자

`fetch` 의 `res.body` 는 `ReadableStream<Uint8Array>` — 바이트 덩어리가 **아무 데서나** 잘려 온다. 한 줄이 두 덩어리에 걸치고, 한글 한 글자(UTF-8 3바이트)가 반으로 잘리기도 한다.

```ts
const decoder = new TextDecoder();
buffer += decoder.decode(value, { stream: true });   // stream: true = 잘린 글자는 다음 덩어리와 이어서
while ((newline = buffer.indexOf('\n')) >= 0) { handleLine(buffer.slice(0, newline)); buffer = buffer.slice(newline + 1); }
```

Java 의 `HttpResponse.BodyHandlers.ofLines()` 가 해 주던 일을 손으로 한다. `test/openAiCompatibleLlmClient.test.ts` 는 가짜 서버가 **7바이트씩** 끊어 보내도 `환불은 7일 이내입니다.` 가 정확히 나오는지 확인한다.

### 3. SSE 쓰기: 줄바꿈이 있으면 줄마다 `data:`

LLM 초안은 문단(`\n`)이 많다. `data: 첫줄\n둘째줄` 로 쓰면 둘째 줄은 이벤트 형식이 깨진다. `sendEvent()` 는 줄마다 `data: ` 를 붙인다 → 브라우저 `EventSource` 가 `\n` 으로 다시 잇는다 (Spring `SseEmitter` 가 해 주던 일). `res.flushHeaders()` 로 헤더를 먼저 보내야 curl·브라우저가 바로 "연결됨" 을 안다.

### 4. 상담원이 창을 닫으면 LLM 도 멈춘다 (Spring 판보다 한 걸음 더)

```ts
const cancel = new AbortController();
res.on('close', () => { if (!res.writableEnded) cancel.abort(); });   // 응답을 다 쓰기 전에 소켓이 닫힘
await assistantService.streamDraft(ticketId, onToken, cancel.signal); // → fetch(signal) → Ollama 연결 끊김 → 생성 중단
```

Spring 판은 클라이언트가 끊겨도 LLM 생성이 끝까지 간다 (GPU 낭비, 실습 과제로 남김). Node 는 `AbortSignal` 하나를 끝까지 넘기면 된다. 주의: `req.on('close')` 가 아니라 **`res.on('close')`** — Node 18+ 에서 `req` 의 close 는 "요청 본문을 다 읽음" 에도 발생한다.

### 5. 스트리밍 타임아웃은 "조각 사이"

`bodyTimeout`(= `LOCAL_LLM_TIMEOUT_MS`)은 **다음 조각까지 최대 대기**다. 전체 시간 제한을 걸면 길고 정상적인 답변이 중간에 잘린다. 멈춘 생성(GPU 행, 큐 정체)만 잡는다.

### 6. TTFT 로그

```
llm provider=local stream=true model=qwen2.5:7b in=… out=… finish=stop ttftMs=… elapsedMs=…
```

## 실행 & 확인

```bash
cd 09-backend-integration/node/support-assistant && npm run dev
curl -N -X POST localhost:8091/assistant/tickets/1/draft/stream      # -N: curl 버퍼링 끄기
curl -N -X POST localhost:8091/assistant/tickets/999/draft/stream    # event: error
npm test
```

## 실제로 돌려본 결과

2026-12-03, M2 24GB, qwen2.5:7b (Ollama 0.40.19), **PC 부하 매우 높음** (load average 600~750, Ollama 를 다른 작업과 공유 — gemma3:4b 와 번갈아 올라감). `LOCAL_LLM_TIMEOUT_MS=600000` 으로 실행.

| 확인 | 결과 |
| --- | --- |
| `npm test` | ✅ 15개 통과 (파서 4 + 분류 4 + 클라이언트 7: 7바이트 조각·한글 분할, 멈춘 스트림 503, abort → 취소 포함) |
| 문의 1 스트리밍 | ✅ 헤더 1.98s 에 도착(200), token 이벤트 **278개**, 서버 로그 `in=173 out=293 finish=stop ttftMs=260334 elapsedMs=349130` |
| done 이벤트 | ✅ `{"model":"qwen2.5:7b","inputTokens":173,"outputTokens":293}` |
| 여러 줄 data | ✅ 받은 초안의 문단·번호 목록 줄바꿈이 그대로 (줄마다 `data:` 처리 확인) |
| 없는 문의 999 | ✅ 200 + `event: error` `{"message":"문의를 찾을 수 없습니다. id=999"}` |
| 경로 변수 `abc` | ✅ 400 (SSE 를 열기 전에 검사) |
| 클라이언트 끊김 | ✅ 첫 시도 중 클라이언트를 끊자 로그 `stream client disconnected ticket=1 (LLM 호출 취소)` |

> TTFT 260초 — 첫 글자 뒤 293토큰은 89초였으니, 대부분은 생성 전 대기다 (모델 교체·다른 작업의 요청 처리로 추정). 스트리밍이 없었다면 상담원은 6분 가까이 빈 화면을 본다. 부하 없을 때 Spring 판 측정은 13~29초 ([step01b](../../../spring/support-assistant/steps/step01b-llm-provider.md)).
>
> ⚠️ 초안 내용: "상품 수령 후 14일 이내에만 환불이 가능" 처럼 **정책을 지어냈다** (system 에 "지어내지 말고 [확인 필요]" 라고 했는데도). 다른 곳에는 `[확인 필요: 배송 상태 확인]` 을 잘 붙였다. → 문서 검색(step07) 과 평가(step08)가 필요한 이유.

## 실습 과제

- [ ] 연습장(`node/practice`) step02: SSE 한 줄 해석기 (`npx vitest run test/step02` 초록 6개)
- [ ] 스트리밍 중 curl 을 Ctrl+C → 앱 로그 `stream client disconnected (LLM 호출 취소)` + `ollama ps` / Ollama 로그로 생성이 멈췄는지 확인 (Spring 판과 비교)
- [ ] `sendEvent` 에서 줄마다 `data:` 붙이기를 빼고 브라우저 `EventSource` 로 받아 보기 → 문단이 어떻게 깨지나
- [ ] (프론트) `fetch` + `ReadableStream` 으로 받아 화면에 이어 붙이기 → [프론트 연동](../../../../docs/integration-frontend.md)

## 다음

→ [Step 03. 문의 자동 분류](step03-classification.md)
