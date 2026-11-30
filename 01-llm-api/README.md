# 01. LLM API

> 목표: LLM 을 "외부 API 하나"로 다룰 수 있게 된다.
> 선행: [00-concepts](../00-concepts/README.md) 의 1~7번, [환경 설정](../docs/setup.md)

## 이 단계에서 배우는 것

| 순서 | 파일 | 개념 | 한 줄 요약 |
| --- | --- | --- | --- |
| 0 | `common.py` | 클라이언트 / 모델 / 옵션 | 모든 예제의 공통 설정 (Spring `@Configuration`) |
| 1 | `01_basic.py` | 기본 호출, system, 토큰 | 질문 보내고 답 받기 + 비용 확인 |
| 2 | `02_stream.py` | 스트리밍 | 답을 생성되는 대로 받기 |
| 3 | `03_structured.py` | 구조화 출력 | 답을 DTO(JSON) 로 받기 |
| 4 | `04_multiturn.py` | 멀티턴 / stateless | LLM 은 기억이 없다 → 대화 기록을 매번 보낸다 |
| 5 | `app.py` | FastAPI 연동 | 위 내용을 REST API 로 감싸기 |
| 6 | `05_local_llm.py` | **자체 LLM** (Ollama) | 같은 일을 사내 모델로: OpenAI 호환 API, `base_url` 만 바꾼다 |

**순서대로 실행하면서 각 파일 상단 주석을 먼저 읽는다.** 그 다음 `practice/` 실습을 푼다.

### 실습 (`practice/`)

예제 파일이 정답이고, 실습 파일은 핵심 부분이 `TODO` 로 비어 있다. 직접 채워서 실행되게 만든다.

| 파일 | 할 일 | 정답 |
| --- | --- | --- |
| `ex01_basic.py` | system/질문 작성, 응답에서 text 꺼내기, 토큰 출력 | `01_basic.py` |
| `ex02_stream.py` | 스트리밍으로 바꾸고 "첫 글자까지 시간" 측정 | `02_stream.py` |
| `ex03_structured.py` | 고객 문의 분류 DTO 설계 + 분류 | `03_structured.py` |
| `ex04_multiturn.py` | 대화 기록 유지 + 최근 N턴만 남기기 | `04_multiturn.py` |
| `ex05_api.py` | 문의 분류 API (`POST /tickets/classify`) | `app.py` |

```bash
python 01-llm-api/practice/ex01_basic.py
uvicorn ex05_api:app --app-dir 01-llm-api/practice --reload
```

## 실행

```bash
# 저장소 루트에서 (처음 한 번: docs/setup.md 참고)
conda activate ai-basic     # 처음 한 번: conda env create -f environment.yml
cp .env.example .env   # ANTHROPIC_API_KEY 입력

python 01-llm-api/01_basic.py
python 01-llm-api/02_stream.py
python 01-llm-api/03_structured.py
python 01-llm-api/04_multiturn.py
python 01-llm-api/05_local_llm.py     # Ollama 필요 (docs/self-hosted-llm.md)

uvicorn app:app --app-dir 01-llm-api --reload
```

서버 테스트:

```bash
# 일반 응답
curl -X POST localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"안녕"}'

# 스트리밍 (-N: curl 버퍼링 끄기 → 글자가 흘러나오는 게 보임)
curl -N -X POST localhost:8000/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"FastAPI 장점 알려줘"}'
```

또는 브라우저에서 http://localhost:8000/docs → Swagger UI 에서 바로 호출.

---

## 개념 설명

### 1. 요청 구조

```python
client.messages.create(
    model="claude-opus-5-5",     # 어떤 모델에게
    max_tokens=16000,            # 답변 최대 길이
    system="너는 ...",            # 역할과 규칙
    messages=[                   # 대화 내용
        {"role": "user", "content": "질문"},
    ],
)
```

HTTP 로 보면 그냥 이것이다:

```
POST https://api.anthropic.com/v1/messages
x-api-key: sk-ant-...
{ "model": "...", "max_tokens": 16000, "system": "...", "messages": [...] }
```

SDK 는 이 HTTP 호출 + 재시도 + 타입 변환을 대신 해주는 래퍼다. (Java 의 RestTemplate 래퍼 클라이언트 같은 것)

### 2. 응답 구조

```python
response.content       # [TextBlock(type="text", text="..."), ...]  ← 문자열이 아니라 블록 리스트
response.stop_reason   # "end_turn" | "max_tokens" | "refusal" | "tool_use"
response.usage         # input_tokens, output_tokens
```

- `content` 가 리스트인 이유: 답변 안에 텍스트뿐 아니라 "툴 호출 요청(tool_use)", "생각 과정(thinking)" 같은 블록이 섞여 올 수 있어서. → 02 단계에서 tool_use 를 다룬다.
- **항상 `stop_reason` 부터 확인**하는 습관:

| stop_reason | 의미 | 대응 |
| --- | --- | --- |
| `end_turn` | 정상 종료 | 그대로 사용 |
| `max_tokens` | 길이 제한으로 잘림 | `max_tokens` 늘리기 |
| `refusal` | 안전 필터로 거절 | 사용자에게 안내 |
| `tool_use` | 툴 호출 요청 | 02 단계 |

### 3. 토큰과 비용

- 비용 = (입력 토큰 × 입력 단가) + (출력 토큰 × 출력 단가). 출력 단가가 입력보다 몇 배 비싸다.
- 입력 토큰 = system + 대화 기록 전체 → **대화가 길어질수록 매 요청이 비싸진다** (`04_multiturn.py` 에서 직접 확인).
- 실무에서는 요청마다 `usage` 를 로그로 남겨서 비용을 추적한다 (07 LLMOps).

### 4. 스트리밍은 언제?

| 상황 | 방식 |
| --- | --- |
| 사람이 화면에서 답을 기다림 (채팅) | 스트리밍 |
| 답이 길다 | 스트리밍 (타임아웃 방지) |
| 결과를 코드가 받아서 처리 (분류, 추출) | 일반 호출 + 구조화 출력 |
| 배치 작업 | 일반 호출 |

### 5. 구조화 출력은 왜 중요한가

```
자유 텍스트: "이 로그는 order-api 의 DB 커넥션 풀 고갈 문제로 보이며 심각도는 높습니다..."
            → 코드에서 서비스명, 심각도를 어떻게 꺼내지? (정규식? 😱)

구조화 출력: {"service": "order-api", "severity": "high", ...}
            → result.severity 로 바로 사용, DB 저장, 알림 발송
```

**백엔드에서 LLM 을 쓰는 대부분의 기능은 사실 구조화 출력이다.** (분류, 추출, 태깅, 요약 후 저장 ...)

### 6. 동기 vs 비동기 클라이언트

| | 동기 `Anthropic()` | 비동기 `AsyncAnthropic()` |
| --- | --- | --- |
| 호출 | `client.messages.create(...)` | `await client.messages.create(...)` |
| 용도 | 스크립트, 배치 | FastAPI 같은 웹 서버 |
| 이유 | 단순함 | LLM 응답 기다리는 수십 초 동안 다른 요청 처리 |

Java 로 치면: 동기 = 일반 블로킹 호출, 비동기 = WebFlux / CompletableFuture.

---

## 자주 막히는 곳

- `ModuleNotFoundError: common` → 저장소 루트에서 `python 01-llm-api/xxx.py` 로 실행
- 인증 에러 → `.env` 위치(저장소 루트)와 키 확인. [setup.md 에러 표](../docs/setup.md#자주-나는-에러)
- 답이 중간에 끊김 → `stop_reason == "max_tokens"` 인지 확인

## 체크리스트

- [ ] `01_basic.py` 실행하고 입력/출력 토큰 수 확인
- [ ] `02_stream.py` 로 글자가 흘러나오는 것 확인
- [ ] `03_structured.py` 의 클래스에 필드를 하나 추가해보고 결과 확인
- [ ] `04_multiturn.py` 로 3턴 이상 대화하며 입력 토큰이 늘어나는 것 확인
- [ ] `/chat`, `/chat/stream` 을 curl 과 Swagger 로 호출
- [ ] (응용) `/chat` 에 `system` 프롬프트를 요청 바디로 받도록 바꿔보기

## 다음 단계

→ [02. Tool Calling / MCP](../02-tool-calling-mcp/README.md): LLM 이 내 서버의 함수를 호출하게 만들기
