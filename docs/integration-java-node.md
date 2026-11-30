# 기존 Java / Node.js 프로젝트에 AI 붙이기

이 저장소의 예제는 Python 이지만, 실무에서는 **이미 돌아가는 Spring Boot / Node.js 서버**에 AI 기능을 붙이는 경우가 대부분이다.
핵심은 **LLM 은 그냥 외부 HTTP API** 라는 것. 언어와 상관없이 붙일 수 있다.

## 붙이는 방법 3가지

```mermaid
flowchart TB
    subgraph A[방법 1: SDK 직접 호출]
        A1[Spring Boot / Node 서버] -->|Anthropic SDK| A2[LLM API]
    end
    subgraph B[방법 2: AI 서비스 분리]
        B1[Spring Boot / Node 서버] -->|HTTP| B2[Python FastAPI<br/>AI 서비스] -->|SDK| B3[LLM API]
    end
    subgraph C[방법 3: MCP 서버로 기능 노출]
        C1[AI 클라이언트<br/>Claude Desktop 등] -->|MCP| C2[MCP 서버] -->|기존 API 호출| C3[Spring Boot / Node 서버]
    end
```

| 방법 | 언제 | 장점 | 단점 |
| --- | --- | --- | --- |
| **1. SDK 직접 호출** | 요약, 분류, 초안 생성, 간단한 RAG | 가장 단순. 기존 코드/트랜잭션/권한 그대로 사용 | AI 관련 라이브러리는 Python 쪽이 더 풍부 |
| **2. AI 서비스 분리** | 문서 파싱, 청킹, 평가 등 AI 로직이 커질 때 | Python AI 생태계 활용, AI 쪽만 독립 배포/확장 | 서비스가 하나 늘어남 (네트워크, 배포, 인증) |
| **3. MCP 서버** | 사내 시스템 기능을 AI 도구(Claude 등)에서 쓰게 할 때 | 한 번 만들면 여러 AI 클라이언트에서 재사용 | 사내 업무 도구용. 고객 기능에는 1, 2번 |

> **추천 시작점**: 방법 1. 기존 Spring Boot 서비스에 `SupportAssistantService` 하나 추가하는 것부터.
> AI 로직이 커지면 그때 방법 2로 분리한다.
> (→ [고객지원 예시](notes/rag-support-assistant.md) 가 바로 방법 1 구조)

---

## 방법 1-A. Spring Boot (Java SDK)

### 의존성

```groovy
// build.gradle
implementation("com.anthropic:anthropic-java:3.3.0")   // 버전은 Maven Central 에서 최신 확인
```

### 설정 (Bean)

```java
@Configuration
public class AnthropicConfig {

    @Bean
    public AnthropicClient anthropicClient() {
        // 환경변수 ANTHROPIC_API_KEY 를 읽는다. 키를 application.yml 에 하드코딩하지 말 것.
        return AnthropicOkHttpClient.fromEnv();
    }
}
```

### Service

```java
import com.anthropic.client.AnthropicClient;
import com.anthropic.models.messages.Message;
import com.anthropic.models.messages.MessageCreateParams;

@Service
@RequiredArgsConstructor
public class SupportAssistantService {

    private static final String MODEL = "claude-opus-5-5";
    private final AnthropicClient client;

    public String draftAnswer(String ticketContent, String relatedDocs) {
        MessageCreateParams params = MessageCreateParams.builder()
            .model(MODEL)
            .maxTokens(16000L)
            .system("너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다. "
                  + "<documents> 안의 내용에만 근거해서 답한다.")
            .addUserMessage("<documents>" + relatedDocs + "</documents>\n"
                          + "<ticket>" + ticketContent + "</ticket>")
            .build();

        Message response = client.messages().create(params);

        // content 는 블록 리스트 → text 블록만 이어 붙임
        StringBuilder sb = new StringBuilder();
        response.content().forEach(block ->
            block.text().ifPresent(t -> sb.append(t.text())));
        return sb.toString();
    }
}
```

### Controller

```java
@RestController
@RequestMapping("/assistant")
@RequiredArgsConstructor
public class AssistantController {

    private final SupportAssistantService assistantService;

    @PostMapping("/draft")
    public DraftResponse draft(@RequestBody DraftRequest req) {
        // 실제로는 Service 안에서: 문의 조회 → 임베딩 → pgvector 검색 → LLM 호출
        String answer = assistantService.draftAnswer(req.ticketContent(), req.relatedDocs());
        return new DraftResponse(answer);
    }
}
```

### 스트리밍 (SseEmitter)

```java
import com.anthropic.core.http.StreamResponse;
import com.anthropic.models.messages.RawMessageStreamEvent;

@PostMapping(value = "/draft/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public SseEmitter draftStream(@RequestBody DraftRequest req) {
    SseEmitter emitter = new SseEmitter(0L);   // 타임아웃 없음 (긴 답변 대비)

    executor.submit(() -> {                    // 요청 스레드를 막지 않도록 별도 스레드
        MessageCreateParams params = MessageCreateParams.builder()
            .model("claude-opus-5-5")
            .maxTokens(64000L)
            .addUserMessage(req.ticketContent())
            .build();

        try (StreamResponse<RawMessageStreamEvent> stream =
                 client.messages().createStreaming(params)) {
            stream.stream()
                .flatMap(event -> event.contentBlockDelta().stream())
                .flatMap(delta -> delta.delta().text().stream())
                .forEach(text -> {
                    try { emitter.send(text.text()); }
                    catch (IOException e) { throw new UncheckedIOException(e); }
                });
            emitter.complete();
        } catch (Exception e) {
            emitter.completeWithError(e);
        }
    });
    return emitter;
}
```

### Spring 개발자가 챙길 것

- **타임아웃**: LLM 응답은 수 초~수십 초. 기존 API 타임아웃(예: 3초) 설정에 걸리지 않게 분리.
- **트랜잭션 밖에서 호출**: `@Transactional` 안에서 LLM 을 부르면 DB 커넥션을 수십 초 잡고 있게 된다.
  → 조회(트랜잭션) → LLM 호출(트랜잭션 밖) → 저장(트랜잭션) 으로 나눈다.
- **비동기/스레드**: 스트리밍은 별도 스레드 또는 WebFlux / 가상 스레드(Java 21) 사용.
- **에러 처리**: `RateLimitException`(429) 은 재시도, 400 은 요청 수정. SDK 가 기본 2회 자동 재시도.
- **Spring AI**: Spring 진영에는 여러 LLM 을 추상화한 Spring AI 프레임워크도 있다.
  처음에는 공식 SDK 로 원리를 익히고, 여러 모델을 갈아끼울 필요가 생기면 검토.

---

## 방법 1-B. Node.js (TypeScript SDK)

### 설치

```bash
npm install @anthropic-ai/sdk
```

### Express 예시

```typescript
import express from "express";
import Anthropic from "@anthropic-ai/sdk";

const app = express();
app.use(express.json());

const client = new Anthropic(); // ANTHROPIC_API_KEY 환경변수 자동 사용
const MODEL = "claude-opus-5-5";

// 일반 응답
app.post("/assistant/draft", async (req, res) => {
  const response = await client.messages.create({
    model: MODEL,
    max_tokens: 16000,
    system: "너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다.",
    messages: [{ role: "user", content: req.body.ticketContent }],
  });

  // content 는 블록 배열 → type 으로 좁혀서 text 만
  const answer = response.content
    .filter((b) => b.type === "text")
    .map((b) => b.text)
    .join("");

  res.json({ answer, usage: response.usage });
});

// 스트리밍 응답 (SSE)
app.post("/assistant/draft/stream", async (req, res) => {
  res.setHeader("Content-Type", "text/event-stream");

  const stream = client.messages.stream({
    model: MODEL,
    max_tokens: 64000,
    messages: [{ role: "user", content: req.body.ticketContent }],
  });

  for await (const event of stream) {
    if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
      res.write(`data: ${JSON.stringify(event.delta.text)}\n\n`);
    }
  }
  res.end();
});

app.listen(3000);
```

### Node 개발자가 챙길 것

- Node 는 원래 비동기라 스트리밍/동시 요청 처리가 자연스럽다.
- NestJS 라면 `AnthropicClient` 를 Provider 로 등록해서 주입하면 Spring 과 같은 구조.
- TypeScript 타입이 SDK 에 다 들어 있으니 응답 타입을 직접 정의하지 말 것.

---

## 방법 2. Python AI 서비스 분리

```
[Spring Boot]  --POST /internal/assistant/draft-->  [FastAPI AI 서비스]  --> LLM API
     │                                                    │
     └── 권한 체크, 문의 조회, 결과 저장                  └── 임베딩, 검색, 프롬프트, LLM 호출
```

- 이 저장소의 `01-llm-api/app.py` 가 바로 그 "AI 서비스" 의 최소 형태.
- 기존 서버는 `RestClient` / `WebClient` / `fetch` 로 내부 API 호출만 하면 된다.
- **권한 체크는 기존 서버에서** 하고, AI 서비스에는 "이 사용자가 볼 수 있는 문서 범위"를 넘겨준다.

## 방법 3. MCP 서버

- MCP SDK 는 Python, TypeScript, Java 등 여러 언어로 나와 있다.
- 기존 서버의 API (예: 주문 조회, 재고 조회) 를 MCP 툴로 감싸면 Claude Desktop / Claude Code 에서 바로 사용 가능.
- 자세한 실습은 [02-tool-calling-mcp](../02-tool-calling-mcp/README.md).

---

## 언어와 상관없이 공통으로 중요한 것

| 항목 | 설명 |
| --- | --- |
| API 키 관리 | 환경변수 / Secret Manager. 코드·yml 에 하드코딩 금지 |
| 타임아웃 | LLM 은 느리다. 일반 API 와 타임아웃을 분리 |
| 재시도 | 429, 5xx 는 재시도 (SDK 기본 2회) |
| `stop_reason` 확인 | `max_tokens`(잘림), `refusal`(거절) 처리 |
| 비용 로깅 | 요청마다 `usage` (입력/출력 토큰) 를 로그로 남김 |
| 권한 | LLM 프롬프트가 아니라 **코드에서** 검사 (검색 단계 필터) |
| 임베딩 | Anthropic 은 임베딩 API 를 제공하지 않는다 → 별도 임베딩 API/모델 사용 (03 단계) |
