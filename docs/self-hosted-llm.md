# 자체 LLM (온프레미스) 고려하기

> 공공기관이나 보안이 엄격한 곳에서는 GPT, Claude, Gemini 같은 **외부 LLM API 를 못 쓰는 경우가 많다.**
> 그래서 이 저장소는 **자체 LLM 을 기본**으로 한다. Claude API 는 "상용 모델이면 어떻게 나오나" 비교용으로만 남긴다.
> (01 단계의 Claude 예제는 이미 작성돼 있어서 유지하되, 이후 단계와 Spring 프로젝트는 자체 LLM 기준.)

## 왜 자체 LLM 인가

| 이유 | 내용 |
| --- | --- |
| 망분리 | 업무망에서 인터넷(외부 API)으로 나갈 수 없음 |
| 데이터 반출 | 민원, 개인정보, 내부 문서를 외부 서버로 보낼 수 없음 |
| 보안 심사 | 외부 SaaS 도입 절차가 길거나 불가 |
| 비용 예측 | 토큰 과금 대신 GPU 서버 고정 비용 |

> 기관마다 정책이 다르다. 실제 프로젝트에서는 **보안 담당자에게 "외부 API 허용 여부, 데이터 반출 기준"을 먼저 확인**한다.

## 무엇이 바뀌고 무엇이 그대로인가

```mermaid
flowchart LR
    APP["Spring Boot<br/>AssistantService"] --> PORT{{"LlmClient<br/>(인터페이스)"}}
    PORT --> A["AnthropicLlmClient<br/>학습용 · 외부 API"]
    PORT --> O["OpenAiCompatibleLlmClient<br/>자체 LLM"]
    O --> OL["Ollama<br/>(개발 PC)"]
    O --> VL["vLLM<br/>(GPU 서버, 운영)"]
    APP --> EMB{{"EmbeddingClient"}}
    EMB --> BGE["bge-m3 등<br/>로컬 임베딩 모델"]
    APP --> PG[("PostgreSQL + pgvector<br/>그대로")]
```

| 구성 요소 | 외부 API 사용 시 | 자체 LLM 사용 시 |
| --- | --- | --- |
| LLM 호출 | Anthropic API | **vLLM / Ollama** (사내 서버) |
| API 형식 | Anthropic Messages API | 대부분 **OpenAI 호환 API** (`/v1/chat/completions`) |
| 임베딩 | 외부 임베딩 API | **로컬 임베딩 모델** (예: bge-m3) |
| 벡터 DB (pgvector) | 그대로 | 그대로 |
| RAG 구조, 권한 필터, 출처 | 그대로 | 그대로 (오히려 **더 중요**) |
| MCP / Tool Calling 루프 | 그대로 | 그대로. 단 **모델이 툴 호출을 지원해야 함** |
| 프론트 | 그대로 | 그대로 (백엔드 API 만 부르므로) |

**핵심**: 바뀌는 건 "LLM 을 부르는 한 군데" 뿐이다. 그래서 처음부터 **인터페이스 뒤에 숨긴다**.

## 서빙 도구: Ollama vs vLLM

| | Ollama | vLLM |
| --- | --- | --- |
| 용도 | **개발 PC**, 데모, 소규모 | **운영 GPU 서버**, 동시 사용자 多 |
| 설치 | 앱 하나 (Mac/Windows/Linux) | Python + NVIDIA GPU (Docker 이미지 제공) |
| 성능 | 혼자 쓰기 충분 | 동시 요청 처리(배칭)에 강함 |
| API | 자체 API + **OpenAI 호환** (`/v1`) | **OpenAI 호환** |
| Mac (M 시리즈) | 지원 (Metal) | 사실상 운영용 아님 |

→ Ollama 가 처음이면 [Ollama 가이드](ollama.md) 부터.

→ 개발은 Ollama, 운영은 vLLM. **둘 다 OpenAI 호환 API** 라서 앱 코드는 URL 만 바꾸면 된다.

Java 로 치면: JDBC 인터페이스는 그대로 두고 드라이버(URL)만 바꾸는 것과 같다.

## 모델 고르기

| 기준 | 설명 |
| --- | --- |
| 한국어 성능 | 민원/문서가 한국어 → 한국어 평가셋으로 직접 비교 (06 평가 단계) |
| 크기 vs GPU | 7~8B: 개발 PC / 단일 GPU, 30B~70B: 고사양 GPU 여러 장. 양자화(4bit 등)로 줄일 수 있음 |
| 툴 호출 지원 | Tool Calling / MCP 를 쓰려면 필수 |
| 컨텍스트 길이 | RAG 문서 조각을 얼마나 넣을 수 있나 |
| **라이선스** | 공공/상업 사용 가능 여부. 모델마다 다름 → **반드시 확인** |

후보 계열 (예시, 버전과 라이선스는 도입 시점에 확인): Qwen, Llama, Gemma, Mistral, 국내 기업 공개 모델(EXAONE 등).

## 자체 LLM 에서 달라지는 실무 포인트

1. **품질이 대형 상용 모델보다 낮을 수 있다**
   → 모델이 "알아서" 해주는 부분이 줄어든다. **RAG(근거 문서 제공), 명확한 프롬프트, 구조화 출력**이 더 중요해진다.
2. **구조화 출력**: vLLM/Ollama 의 JSON 스키마 강제 기능(guided decoding / `format`) 사용 + 백엔드에서 **반드시 검증**.
3. **Tool Calling**: 모델과 서빙 설정에 따라 지원 여부가 다르다 (vLLM 은 툴 파서 옵션 필요). 안 되면 "코드가 순서를 정하는 워크플로"로 대체.
4. **임베딩도 로컬**: 문서 등록과 질문 임베딩 모두 **같은 모델**로. 모델을 바꾸면 벡터 차원이 바뀌므로 **전체 재임베딩**.
5. **용량 계획**: 토큰 비용 대신 **GPU 메모리, 동시 사용자 수, 응답 지연**을 계산.
6. **평가셋 필수**: 모델 교체/업그레이드 때마다 같은 평가셋으로 비교 (06 단계).

## Spring 에서의 선택지

| 방법 | 설명 | 언제 |
| --- | --- | --- |
| 직접 인터페이스 (`LlmClient`) + 어댑터 | 얇은 인터페이스 하나, 구현체는 Anthropic SDK / `RestClient` 로 OpenAI 호환 호출 | **이 저장소** (구조를 눈으로 이해) |
| Spring AI | `ChatClient` 하나로 Ollama, OpenAI 호환, Anthropic 등을 설정만으로 교체. MCP, pgvector 지원 | **실제 프로젝트**에서 검토 |

이 저장소에서는 직접 만들어서 원리를 보고, 실전 저장소에서 Spring AI 도입을 검토한다.

## 이 저장소의 진행

| 위치 | 할 일 |
| --- | --- |
| Python 01 | `05_local_llm.py`: Ollama 의 OpenAI 호환 API 호출 → Claude 결과와 비교 |
| Python 03 | 로컬 임베딩 모델 (bge-m3, Ollama) 로 임베딩 → **임베딩 제공자 결정 완료** |
| Spring step01b | `LlmClient` 인터페이스 도입, `ai.provider=anthropic \| local` 설정으로 교체 |
| docker-compose | `ollama` 서비스 추가 (선택 실행) |
| Spring step08 | 같은 평가셋으로 Claude vs 자체 모델 비교 |

개발 PC 준비 (Mac) — 자세한 설명은 [Ollama 가이드](ollama.md):

```bash
brew install ollama
ollama serve                     # 또는 Ollama 앱 실행
ollama pull qwen2.5:7b           # 예시 모델 (약 4~5GB). 모델은 바뀔 수 있음
ollama pull bge-m3               # 임베딩 모델

# OpenAI 호환 API 확인
curl localhost:11434/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"qwen2.5:7b","messages":[{"role":"user","content":"안녕"}]}'
```
