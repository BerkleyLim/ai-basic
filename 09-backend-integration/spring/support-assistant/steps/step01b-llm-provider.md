# Step 01b. LLM 교체 구조 — 자체 LLM(Ollama) 기본, Claude 는 비교용

> 목표: 같은 "답변 초안" 기능이 **외부 API 없이 사내 LLM 으로** 돌아가게 한다. 설정 한 줄로 LLM 을 바꿀 수 있게.
> 선행: [step01](step01-llm-draft.md), Python [`01-llm-api/05_local_llm.py`](../../../../01-llm-api/05_local_llm.py), [자체 LLM 문서](../../../../docs/self-hosted-llm.md), [Ollama 가이드](../../../../docs/ollama.md)

> 📌 노트 인용 — [결론](../../../../docs/notes/rag-support-assistant.md#결론)
>
> 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
>
> → 노트의 "LLM 호출" 이 외부 API 일 필요는 없다. 공공·보안 환경에서는 **사내 GPU 서버의 모델**이 그 자리에 들어간다.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    AS["AssistantService"] --> P{{"LlmClient<br/>(인터페이스)"}}
    P -- "ai.provider=local (기본)" --> L["OpenAiCompatibleLlmClient"]
    P -- "ai.provider=anthropic" --> A["AnthropicLlmClient"]
    L -- "POST /v1/chat/completions" --> O["Ollama :11434<br/>(개발 PC)"]
    L -. "base-url 만 변경" .-> V["vLLM :8000<br/>(운영 GPU 서버)"]
    A --> C["Claude API<br/>(비교용)"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class AS,P,L,O,A done
    class V,C todo
```

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class LlmClient {
        <<interface>>
        +generate(LlmRequest) LlmResult
    }
    class LlmRequest {
        <<record>>
        String system
        String userMessage
    }
    class LlmResult {
        <<record>>
        String text
        FinishReason finishReason
        String model
        long inputTokens
        long outputTokens
    }
    class FinishReason {
        <<enum>>
        STOP
        LENGTH
        REFUSAL
        OTHER
    }
    class OpenAiCompatibleLlmClient {
        -RestClient restClient
        stop / length / content_filter 변환
    }
    class AnthropicLlmClient {
        -AnthropicClient client
        end_turn / max_tokens / refusal 변환
    }
    class AssistantService {
        -LlmClient llmClient
        +draft(ticketId)
    }
    LlmClient <|.. OpenAiCompatibleLlmClient
    LlmClient <|.. AnthropicLlmClient
    AssistantService --> LlmClient
    LlmClient ..> LlmRequest
    LlmClient ..> LlmResult
    LlmResult --> FinishReason
```

## 추가 / 변경한 파일

| 파일 | 역할 | Python 대응 |
| --- | --- | --- |
| `ai/LlmClient.java` | 인터페이스 + 공통 요청/응답/종료 사유 | |
| `ai/local/OpenAiCompatibleLlmClient.java` | 자체 LLM 호출 (`RestClient`, SDK 없음) | `05_local_llm.py` |
| `ai/local/LocalLlmConfig.java` | `ai.provider=local` (기본) 일 때 Bean 등록 | |
| `ai/anthropic/AnthropicLlmClient.java` | step01 의 Claude 호출 코드를 옮김 | `01_basic.py` |
| `ai/anthropic/AnthropicLlmConfig.java` | `ai.provider=anthropic` 일 때 Bean 등록 | |
| `ai/AiProperties.java` | `ai.provider`, `ai.local.*`, `ai.anthropic.*` | |
| `ai/LlmUnavailableException.java` | LLM 서버 연결 실패 → **503** | |
| `ai/LlmServerException.java` | LLM 서버 에러 응답 → **502** | |
| `assistant/AssistantService.java` | `LlmClient` 만 사용 (어떤 LLM 인지 모름) | |
| `assistant/AssistantDto.java` | 응답에 `model` 추가 | |
| (삭제) `ai/AnthropicConfig.java` | `ai/anthropic/` 로 이동 | |

## 핵심 포인트

### 1. 서비스는 인터페이스만 안다

```java
private final LlmClient llmClient;   // Ollama 인지 vLLM 인지 Claude 인지 모른다
```

- JDBC 와 같다. 코드는 `DataSource` 만 알고, MySQL ↔ PostgreSQL 은 설정이 결정한다.
- 바꾸는 방법: `AI_PROVIDER=anthropic` (환경변수) 또는 `application.yml` 의 `ai.provider`.
- `@ConditionalOnProperty` 로 **선택된 구현체 하나만** Bean 으로 등록된다.

### 2. Ollama 와 vLLM 은 같은 API → 클래스 하나로 둘 다

```yaml
ai.local.base-url: http://localhost:11434/v1     # 개발 (Ollama)
ai.local.base-url: http://gpu-server:8000/v1     # 운영 (vLLM) ← 이것만 바뀜
```

둘 다 **OpenAI 호환 API** (`POST /v1/chat/completions`) 를 제공한다. 사실상 업계 표준 형식이라 사내 LLM 게이트웨이도 대부분 이 형식이다.

### 3. SDK 없이 `RestClient` 로

- OpenAI 호환 API 는 JSON 몇 개 필드뿐이라 **평범한 사내 API 호출과 똑같이** 짤 수 있다.
- 폐쇄망에서 라이브러리 반입이 까다로울 때도 유리하다 (Spring 기본 기능만 사용).

### 4. 타임아웃을 두 개로 나눈다

```java
connectTimeout(5초)    // 서버가 죽었으면 빨리 실패 → 503
readTimeout(120초)     // 생성은 오래 걸릴 수 있음
```

LLM 서버가 내려갔는데 120초씩 기다리면 사용자 요청이 줄줄이 쌓인다. **연결은 짧게, 생성은 길게.**

### 5. 종료 사유를 공통으로 맞춘다

| 공통 `FinishReason` | Claude `stop_reason` | OpenAI 호환 `finish_reason` |
| --- | --- | --- |
| `STOP` | `end_turn` | `stop` |
| `LENGTH` | `max_tokens` | `length` |
| `REFUSAL` | `refusal` | `content_filter` |

서비스 코드는 공통 enum 만 본다 → LLM 을 바꿔도 "잘림이면 422" 같은 규칙이 그대로.

### 6. 에러를 운영 관점으로 나눈다

| 상황 | 예외 | 응답 | 운영자가 볼 곳 |
| --- | --- | --- | --- |
| Ollama/vLLM 다운, 타임아웃 | `LlmUnavailableException` | **503** | 서빙 프로세스, GPU, 네트워크 |
| 모델 이름 틀림, 서버 내부 오류 | `LlmServerException` | **502** | 서빙 로그, 모델 목록 |
| 잘림 / 거절 | `AiResponseException` | 422 | max-tokens, 프롬프트 |

### 7. 요청마다 한 줄 로그

```
llm provider=local model=qwen2.5:7b in=152 out=187 finish=stop elapsedMs=8423
```

모델, 토큰, 지연시간. 07 운영 단계에서 이걸 **지표(Prometheus)** 로 바꾼다.

## 실행 & 확인

```bash
# 1. 자체 LLM 준비 (처음 한 번) — 설명: docs/ollama.md
brew install ollama
brew services start ollama          # 백그라운드 실행 (중지: brew services stop ollama)
ollama pull qwen2.5:7b              # 약 4.7GB
ollama list                         # 받은 모델 확인

# 2. DB + 앱
docker compose up -d --wait         # 저장소 루트
cd 09-backend-integration/spring/support-assistant && ./gradlew bootRun

# 3. 초안 요청 (API 키 없이 로컬 모델로)
curl -s -X POST localhost:8090/assistant/tickets/1/draft | python3 -m json.tool
```

Claude 로 바꿔서 비교:

```bash
AI_PROVIDER=anthropic ./gradlew bootRun     # .env 에 ANTHROPIC_API_KEY 필요
```

장애 재현 (운영 연습):

```bash
brew services stop ollama
curl -s -X POST localhost:8090/assistant/tickets/1/draft   # → 503 "AI 서버에 연결할 수 없습니다"
brew services start ollama
```

## 실제로 돌려본 결과 (M2 24GB, qwen2.5:7b)

| 요청 | 결과 | 시간 | 토큰 (in/out) |
| --- | --- | --- | --- |
| Python `05_local_llm.py` (첫 호출) | 200 | 28.6초 (모델 로딩 포함) | 68 / 74 |
| 문의 1 (환불) 초안 | 200 | 13.6초 | 173 / 171 |
| 문의 2 (로그인) 초안 | 200 | 29.0초 | 177 / 244 |
| Ollama 중지 후 요청 | **503** | 0.05초 (연결 타임아웃 분리 효과) | - |

관찰한 것:

- `[확인 필요: ...]` 규칙은 대체로 지켰다.
- 그런데 문의 2 초안이 **"변경된 비밀번호 내용을 알려주시면"** 이라고 썼다 → 고객에게 비밀번호를 요구하는 **보안상 위험한 답변**.
  - 작은 로컬 모델일수록 이런 실수가 잦다. 그래서 노트의 원칙대로 **자동 발송이 아니라 상담원 검토용 "초안"** 이다.
  - step08 (평가, 가드레일) 에서 "비밀번호/개인정보 요구 금지" 를 규칙 + 평가셋으로 잡는다.
- `[회사명]` 같은 자리표시자도 나왔다 → system 프롬프트에 회사명/서명 규칙을 넣으면 줄어든다.
- 7B 모델은 맥에서 한 건에 10~30초. 그래서 다음 step 이 **스트리밍**이다.

## 실습 과제

- [ ] 샘플 문의 3개로 초안을 만들고 `elapsedMs` 와 토큰 수를 기록 (첫 호출 vs 두 번째 호출 지연 차이는 왜?)
- [ ] `LOCAL_LLM_MODEL` 을 존재하지 않는 이름으로 → 502 와 로그 확인
- [ ] Ollama 를 내려서 503 확인 → 앱 로그에서 원인을 찾는 데 몇 초 걸리는지
- [ ] `max-tokens` 를 30 으로 → 422 (잘림)
- [ ] (Claude 키가 있다면) 같은 문의로 Claude vs 로컬 모델 초안 품질 비교 → `[확인 필요]` 표시를 잘 지키는 쪽은?
- [ ] (도전) 다른 모델 하나 더 받아서 (`ollama pull ...`) 설정만 바꿔 비교

## 다음

→ Step 02. 초안 스트리밍 (SSE) — 로컬 모델은 더 느려서 스트리밍이 더 중요하다
