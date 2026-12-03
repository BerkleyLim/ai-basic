# Step 02 (Python). 초안 스트리밍 (SSE)

> 목표: "답변 초안 만들기" 를 **글자가 생기는 대로** 흘려보낸다. 이벤트 모양(token / done / error)은 [Spring step02](../../../spring/support-assistant/steps/step02-sse-streaming.md) 와 같다.
> Python 판에서 달라지는 점: **콜백 대신 제너레이터**, `SseEmitter` 대신 `StreamingResponse`, 가상 스레드 대신 **스레드 풀**.
> 선행: [step01](step01-llm-draft.md), [`01-llm-api/02_stream.py`](../../../../01-llm-api/02_stream.py) · 실습: [연습장 step02](../../practice/README.md) (SSE 한 줄 해석기, 테스트 6개)

> 📌 노트 인용 — [전체 아키텍처](../../../../docs/notes/rag-support-assistant.md#전체-아키텍처) 3번
>
> **초안을 보여줄 때**: 상담원이 화면에서 초안과 출처를 검토하고 수정 뒤 발송.
>
> → 상담원이 수십 초 동안 빈 화면을 보지 않게, 첫 글자부터 보여 준다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] -- "POST .../draft/stream<br/>(text/event-stream)" --> R["router.stream_draft<br/>StreamingResponse"]
    R -- "_events() 제너레이터<br/>(next() 는 스레드 풀에서)" --> S["AssistantService.stream_draft<br/>(제너레이터)"]
    S --> T["TicketService.get<br/>(연결 짧게)"]
    S -- "yield from" --> L{{"LlmClient.stream"}}
    L --> O["OpenAiCompatibleLlmClient<br/>httpx stream().iter_lines()"]
    O -- "stream=true" --> OL["Ollama / vLLM"]
    O --> P["SseChunkParser<br/>data: 한 줄 해석"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class R,S,L,O,P done
```

### 구조

```mermaid
classDiagram
    direction LR
    class LlmClient {
        <<ABC>>
        +generate(LlmRequest) LlmResult
        +stream(LlmRequest) Generator~str, None, LlmResult~  기본: generate 후 한 조각
    }
    class OpenAiCompatibleLlmClient {
        +stream() 진짜 스트리밍, TTFT 로그
    }
    class SseChunkParser {
        +parse(line) Chunk | None
    }
    class AssistantService {
        +draft(ticket_id) DraftResponse
        +stream_draft(ticket_id) Generator~str, None, DraftResponse~
    }
    class router {
        +stream_draft() StreamingResponse
        _events() / _token_events()
    }
    class sse {
        sse_event(event, data) str
    }
    LlmClient <|-- OpenAiCompatibleLlmClient
    OpenAiCompatibleLlmClient --> SseChunkParser
    router --> AssistantService
    router --> sse
    AssistantService --> LlmClient
```

## 흐름 (SSE 이벤트)

```
POST /assistant/tickets/1/draft/stream

event: token
data: 안녕하세요          ← 조각마다 (수백 번)

event: done
data: {"model": "qwen2.5:7b", "inputTokens": ..., "outputTokens": ...}
```

실패하면 이미 200 으로 응답을 시작했으므로 **HTTP 상태 대신 `event: error`**:

```
event: error
data: {"message": "문의를 찾을 수 없습니다. id=999"}
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/ai/llm_client.py` | `stream()` 기본 구현 (generate 후 한 조각) | `LlmClient` default 메서드 |
| `app/ai/openai_compatible.py` | `stream=true`, `stream_options.include_usage`, `httpx.Client.stream()` + `iter_lines()`, TTFT 로그 | `HttpClient.ofLines()` |
| `app/ai/sse_chunk_parser.py` | `data: {...}` / `[DONE]` 한 줄 해석 (순수 함수) | `SseChunkParser` |
| `app/assistant/service.py` | `stream_draft` (제너레이터, `yield from`) | `streamDraft(ticketId, onToken)` |
| `app/assistant/sse.py` | `sse_event(event, data)` 문자열 만들기 | `SseEmitter.event()` |
| `app/assistant/router.py` | `POST /draft/stream` → `StreamingResponse`, token/done/error, 끊김 로그 | `AssistantController#streamDraft` |
| `tests/test_sse_chunk_parser.py` | 파서 4개 (Spring 과 같은 내용) | `SseChunkParserTest` |

## 핵심 포인트

### 1. 콜백(Consumer) 대신 제너레이터 — 조각은 yield, 최종 결과는 return

```python
# LlmClient (기본 구현)                         # AssistantService
def stream(self, request):                      def stream_draft(self, ticket_id):
    result = self.generate(request)                 ticket = self._tickets.get(ticket_id)
    yield result.text                               result = yield from self._llm.stream(_request(ticket))
    return result                                   _check_finish(result)
                                                    return _to_response(ticket_id, result)
```

- `yield from` 은 안쪽 조각을 그대로 바깥으로 흘리고, 안쪽의 `return` 값을 받아 온다. Spring 의 `stream(req, onToken)` 이 "조각은 콜백, 결과는 반환값" 이던 것과 같은 모양.
- 바깥(라우터)은 `next()` 로 하나씩 꺼내 `token` 이벤트로 바꾸고, `StopIteration.value` 로 최종 결과를 받아 `done` 이벤트를 만든다 (`_token_events`).
- 제너레이터는 **게으르다**: `service.stream_draft(999)` 를 불러도 아무 일 없고, 첫 `next()` 때 문의 조회 → `NotFoundError`. 그래서 없는 문의도 **200 + error 이벤트** (Spring 과 같은 결과).

### 2. 동기 제너레이터 + StreamingResponse = 스레드 풀 (가상 스레드 대신)

- `StreamingResponse` 에 **동기** 제너레이터를 주면 Starlette 가 `next()` 를 매번 스레드 풀에서 부른다 → 이벤트 루프는 안 막힌다.
- 하지만 스트림 하나가 생성 내내(수십 초) **스레드 하나를 쓴다**. 기본 스레드 풀은 40개 → 동시 스트림이 40개를 넘으면 다른 `def` 요청까지 줄을 선다. Spring 이 "Tomcat 스레드 고갈" 때문에 가상 스레드를 쓴 것과 같은 고민.
- Python 의 대안은 **async**: `httpx.AsyncClient` + `async def` 제너레이터로 바꾸면 기다리는 동안 스레드를 안 쓴다 (이벤트 루프 하나가 수천 연결을 돌림 = 가상 스레드와 같은 효과). 대신 그 경로의 DB 호출도 전부 async 여야 한다 (동기 호출 하나가 루프 전체를 멈춤). 이 step 은 step00 과 같은 동기 모델을 유지했다.

### 3. 클라이언트가 끊기면 — 제너레이터가 닫힌다

- 끊기면 Starlette 가 더 이상 `next()` 를 안 부르고 제너레이터가 닫힌다 → `GeneratorExit` → `_token_events` 의 `finally: tokens.close()` → 안쪽 `with self._http.stream(...)` 블록이 닫히며 **Ollama 연결도 끊는다**. Spring 판은 클라이언트가 끊겨도 LLM 생성이 끝까지 간다고 적었다 (운영상 낭비).
- 단, 스레드가 이미 `next()` 안에서 다음 조각을 기다리는 중이면 그 조각이 올 때까지는 못 멈춘다. 실제로 Ollama 가 생성을 멈추는지는 아래 실습 과제로 확인.

### 4. SSE 형식: `data:` 뒤 공백 한 칸

```python
sse_event("token", " 김민수\n님")  →  "event: token\ndata:  김민수\ndata: 님\n\n"
```

- SSE 규격: 받는 쪽은 `data:` 뒤 **공백 한 칸을 지운다**. 그래서 `data: ` + 조각으로 써야 조각 앞 공백(" 김민수")이 산다. `data:` + 조각으로 쓰면 브라우저 `EventSource` 가 단어 사이 공백을 먹는다.
- 조각 안의 줄바꿈은 `data:` 줄 여러 개로 나눈다 (받는 쪽이 `\n` 으로 다시 잇는다).
- 테스트: `tests/test_assistant_api.py::test_sse_줄바꿈과_앞_공백_보존`.

### 5. TTFT 로그 + httpx read 타임아웃의 의미

```
llm provider=local stream=true model=qwen2.5:7b in=... out=... finish=stop ttftMs=... elapsedMs=...
```

- httpx `read` 타임아웃은 스트리밍에서 **조각 사이 간격** 이다. 조각이 계속 오면 전체가 10분이 넘어도 안 끊긴다 (Spring `HttpRequest.timeout` 은 응답 헤더까지). 전체 상한이 필요하면 따로 시계를 재야 한다.

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant && uvicorn app.main:app --port 8092
curl -N -X POST localhost:8092/assistant/tickets/1/draft/stream       # -N: 버퍼링 끄기
curl -N -X POST localhost:8092/assistant/tickets/999/draft/stream     # 200 + event: error
python -m pytest tests/test_sse_chunk_parser.py tests/test_assistant_api.py
```

## 실제로 돌려본 결과 (2026-12-03, qwen2.5:7b, PC 부하 매우 높음 — 다른 작업과 Ollama 공유)

| 확인 | 결과 |
| --- | --- |
| 단위 테스트 (`test_sse_chunk_parser.py` 4 + API SSE 3) | ✅ 통과 |
| 문의 1 스트리밍 | ✅ token 이벤트 **210개**, 첫 토큰(TTFT) **21.5초**, 전체 192초, done `{"model": "qwen2.5:7b", "inputTokens": 173, "outputTokens": 229}` |
| 같은 문의 일반 초안 (step01, 바로 앞 호출) | 589초 동안 빈 화면 |
| 없는 문의 999 | ✅ HTTP 200 + `event: error` `{"message": "문의를 찾을 수 없습니다. id=999"}` (로그 `stream failed ticket=999`) |
| 실행 스레드 | ✅ `[AnyIO worker thread]` (스레드 풀) |
| 조각 이어 붙이기 | ✅ `data: ` 규칙대로 다시 이으면 공백·줄바꿈이 원문 그대로 |

- curl 의 첫 바이트는 0.58초였다 — 응답 **헤더**는 바로 나가고, 첫 `token` 이벤트는 TTFT(21.5초) 뒤. "연결은 열렸는데 글자가 안 온다" 구간이 TTFT 다.
- token 이벤트(210) < 출력 토큰(229): 빈 조각(`content: ""`)은 보내지 않아서.
- 부하가 같은 시간대에 일반 초안은 589초, 스트리밍은 첫 글자 21초 — 상담원 체감 차이가 스트리밍을 하는 이유다.

## 실습 과제

- [ ] 연습장(`python/practice`) step02: SSE 한 줄 해석기 (`python -m pytest tests/test_step02_sse_chunk_parser.py` 초록 6개)
- [ ] 스트리밍 중 curl 을 Ctrl+C → 앱 로그에 `stream client disconnected` 가 남는지, `ollama ps` / Ollama 로그로 생성이 멈췄는지 (Spring 판과 비교)
- [ ] `LlmClient` 를 상속한 가짜 구현체(`generate` 만 구현)로 스트리밍 엔드포인트를 부르면 "한 조각" 으로 오는지 (`tests/test_assistant_api.py` 참고)
- [ ] (도전) `httpx.AsyncClient` + `async def` 제너레이터로 바꾸고, `[threadName]` 로그가 어떻게 바뀌는지

## 다음

→ [Step 03. 문의 자동 분류](step03-classification.md)
