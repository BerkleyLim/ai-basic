# Step 02. 초안 스트리밍 (SSE)

> 목표: "답변 초안 만들기" 를 누르면 **글자가 생기는 대로** 화면에 흘러나오게 한다. 자체 LLM 은 느려서(한 건 수십 초) 이게 체감 품질을 좌우한다.
> 선행: [step01b](step01b-llm-provider.md), Python [`01-llm-api/02_stream.py`](../../../../01-llm-api/02_stream.py), [07 LLMOps 의 TTFT](../../../../07-llmops/README.md#성능-지표-꼭-외울-것), 설계서 [08 DESIGN.md](../../../../08-integration/DESIGN.md)
> 실습: [연습장(`spring/practice`) step02](../../practice/README.md) (SSE 한 줄 해석기, 테스트 6개)

> 📌 노트 인용 — [전체 아키텍처](../../../../docs/notes/rag-support-assistant.md#전체-아키텍처) 3번
>
> **초안을 보여줄 때**: 상담원이 화면에서 초안과 출처를 검토하고 수정 뒤 발송.
>
> → 상담원이 30초 동안 빈 화면을 보지 않게, 첫 글자부터 보여 준다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] -- "POST .../draft/stream<br/>(text/event-stream)" --> C["AssistantController<br/>SseEmitter"]
    C -- "가상 스레드" --> S["AssistantService.streamDraft"]
    S --> T["TicketService.get<br/>(짧은 readOnly 트랜잭션)"]
    S -- "트랜잭션 밖" --> L{{"LlmClient.stream"}}
    L --> O["OpenAiCompatibleLlmClient<br/>JDK HttpClient ofLines()"]
    O -- "stream=true" --> OL["Ollama / vLLM"]
    O --> P["SseChunkParser<br/>data: 한 줄 해석"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class C,S,L,O,P done
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class LlmClient {
        <<interface>>
        +generate(LlmRequest) LlmResult
        +stream(LlmRequest, Consumer~String~) LlmResult  default: generate 후 한 조각
    }
    class OpenAiCompatibleLlmClient {
        -HttpClient httpClient
        -SseChunkParser parser
        +stream() 진짜 스트리밍, TTFT 로그
    }
    class SseChunkParser {
        +parse(String line) Optional~Chunk~
    }
    class AssistantService {
        +draft(ticketId)
        +streamDraft(ticketId, onToken)
    }
    class AssistantController {
        +draft() JSON
        +streamDraft() SseEmitter
    }
    LlmClient <|.. OpenAiCompatibleLlmClient
    OpenAiCompatibleLlmClient --> SseChunkParser
    AssistantController --> AssistantService
    AssistantService --> LlmClient
```

## 흐름 (SSE 이벤트)

```
POST /assistant/tickets/1/draft/stream      Accept: text/event-stream

event:token   data:안녕하세요         ← 글자 조각 (수백 번)
event:token   data:, 김민수
...
event:done    data:{"model":"qwen2.5:7b","inputTokens":173,"outputTokens":347}
```

실패하면 이미 200 으로 응답을 시작했기 때문에 **HTTP 상태 대신 `event:error`** 로 알린다:

```
event:error   data:{"message":"문의를 찾을 수 없습니다. id=999"}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Python 대응 |
| --- | --- | --- |
| `ai/LlmClient.java` | `stream(request, onToken)` 추가. **기본 구현 = generate 후 한 조각** → Claude 구현체는 안 고쳐도 됨 | |
| `ai/local/OpenAiCompatibleLlmClient.java` | 진짜 스트리밍: `stream=true`, `stream_options.include_usage`, JDK `HttpClient.ofLines()`, **TTFT 로그** | `02_stream.py`, 07 `ops_app.py` |
| `ai/local/SseChunkParser.java` | `data: {...}` / `data: [DONE]` 한 줄 해석 (순수 함수) | |
| `assistant/AssistantService.java` | `streamDraft` 추가, 공통 부분(`request`, `checkFinish`) 분리 | |
| `assistant/AssistantController.java` | `POST /draft/stream` → `SseEmitter`, 가상 스레드, token/done/error 이벤트, 연결 끊김 처리 | |
| `test/.../SseChunkParserTest.java` | 파서 단위 테스트 4개 | |

## 핵심 포인트

### 1. 인터페이스에 default 메서드로 추가 → 기존 구현체 안 깨짐

```java
default LlmResult stream(LlmRequest request, Consumer<String> onToken) {
    LlmResult result = generate(request);   // 스트리밍 미지원 구현체는 한 번에
    onToken.accept(result.text());
    return result;
}
```

`AnthropicLlmClient` 는 손대지 않았다. 자체 LLM 구현체만 진짜 스트리밍으로 덮어쓴다 (OCP).

### 2. 줄 단위로 읽으려면 RestClient 대신 JDK HttpClient

`RestClient` 는 응답을 다 받은 뒤 객체로 바꾸는 방식이다. 스트리밍은 `HttpResponse.BodyHandlers.ofLines()` 로 **도착하는 대로 한 줄씩** 읽는다. 연결 타임아웃(5초)·생성 타임아웃(120초) 분리는 그대로.

### 3. SSE 응답은 오래 걸린다 → 가상 스레드

`SseEmitter` 를 바로 반환하고, 실제 생성은 `Executors.newVirtualThreadPerTaskExecutor()` 에서 한다. 요청 하나가 수십 초 동안 플랫폼 스레드를 잡으면 Tomcat 스레드 풀이 금방 바닥난다. 가상 스레드는 기다리는 동안 OS 스레드를 놓아준다 (Java 21).

### 4. 트랜잭션은 여전히 밖

`streamDraft` 도 문의 조회만 짧은 트랜잭션, LLM 스트리밍은 밖 (step01 원칙). 스트리밍은 더 길어서 더 중요하다.

### 5. TTFT 를 로그로

```
llm provider=local stream=true model=qwen2.5:7b in=173 out=347 finish=stop ttftMs=65396 elapsedMs=160022
```

사용자가 느끼는 속도는 전체 시간이 아니라 **첫 글자까지 시간**이다 (07). step09 에서 Micrometer 지표로.

### 6. Jackson 3

Spring Boot 4 는 Jackson 3 → `tools.jackson.databind.JsonMapper`, `JsonNode.isString() / asString()`. 인터넷 예제 대부분은 Jackson 2 (`com.fasterxml.jackson.databind.ObjectMapper`) 라서 그대로 붙이면 컴파일이 안 된다 (어노테이션 `@JsonProperty` 패키지는 그대로).

## 실행 & 확인

```bash
docker compose up -d --wait                         # 루트: DB
brew services start ollama
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun

# 스트리밍 (-N: curl 버퍼링 끄기 → 조각이 오는 대로 보임)
curl -N -X POST localhost:8090/assistant/tickets/1/draft/stream

# 단위 테스트
./gradlew test --tests "*SseChunkParserTest"
```

## 실제로 돌려본 결과 (2026-12-02, M2 24GB, PC 부하 매우 높음)

| 확인 | 결과 |
| --- | --- |
| `SseChunkParserTest` | ✅ 4개 통과 |
| 문의 1 스트리밍 | ✅ token 이벤트 **329개**, 첫 토큰 **65.6s**, done 160s (`inputTokens 173, outputTokens 347`) |
| 없는 문의 999 | ✅ `event:error` "문의를 찾을 수 없습니다. id=999" |
| 실행 스레드 | ✅ 로그에 `[virtual-52]` (가상 스레드) |

> 같은 요청이 부하 없을 때 13~29초였다 (step01b). 부하 때 첫 글자까지 65초 — 스트리밍이 없으면 상담원은 그 시간 내내 빈 화면을 본다.

## 오해했다가 바로잡은 것: "앞 공백이 사라진다" (2026-12-03)

Python 버전을 만들던 에이전트가 "Spring `SseEmitter` 는 `data:` 뒤에 공백 없이 쓰니 브라우저가 앞 공백을 지울 것" 이라고 의심했다.
나는 라이브러리 바이트코드의 `":"` 상수를 보고 **맞다고 잘못 판단**해서 줄마다 공백을 붙이는 수정을 넣었다. 그런데:

- 실제 응답을 브라우저 규칙(앞 공백 한 칸 제거)으로 이어 붙여 보니 **"안 녕 하세요 ,"** 처럼 모든 조각 사이에 공백이 생겼다 → 내 수정이 오히려 버그
- 이 문서 위 step02 실행 기록에 이미 답이 있었다: `data: {"outputTokens":347,...}` — Spring 7.1 은 **`data: ` (공백 포함)** 으로 쓴다 (`event:` 는 공백 없음). 브라우저는 그 한 칸만 지우므로 원래 토큰이 그대로 남는다
- 그래서 수정을 되돌렸다. **처음 코드가 맞았다.**

교훈: 라이브러리 내부를 추측하기 전에 **실제로 나가는 바이트**를 본다. 스트리밍 테스트는 조각 개수가 아니라 **브라우저 규칙으로 이어 붙인 결과를 원문과 비교**한다.

## 실습 과제

- [ ] 연습장(`spring/practice`) step02: SSE 한 줄 해석기 (`./gradlew test --tests "*step02*"` 초록 6개)
- [ ] 스트리밍 중 curl 을 Ctrl+C → 앱 로그에 `client disconnected` 가 남는지, LLM 생성은 계속되는지 (운영상 낭비 → 취소 전파는 어떻게?)
- [ ] `ai.provider=anthropic` 으로 바꾸면 default 메서드 덕분에 같은 엔드포인트가 "한 조각" 으로 동작하는지
- [ ] (프론트) `fetch` + `ReadableStream` 으로 받아 화면에 이어 붙이기 → [프론트 연동](../../../../docs/integration-frontend.md)

## 다음

→ Step 03. 문의 자동 분류 (구조화 출력 → DB 저장)
