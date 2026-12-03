# 1-1. 모델 서빙과 자체 LLM (Ollama / vLLM)

> [← 개념 목록](README.md) · [← LLM](01-llm.md) · [LLM · Ollama · LangChain 구분 →](01-2-llm-ollama-langchain.md)

> ✅ 직접 해 봄 (2026-12-01)

**한 줄 정의**: 모델 파일(가중치)을 GPU 메모리에 올려 두고, HTTP 요청이 오면 답을 생성해 주는 서버를 **직접 띄우는 것**.

```mermaid
flowchart LR
    subgraph EXT["외부 API 방식"]
        A1["Spring 앱"] -- "인터넷" --> C1["Claude / GPT<br/>(회사 밖)"]
    end
    subgraph SELF["자체 LLM 방식 (이 저장소 기본)"]
        A2["Spring 앱"] -- "사내망 HTTP" --> S2["서빙 서버<br/>Ollama / vLLM"]
        S2 --> M2["모델 파일<br/>(GPU 메모리에 로딩)"]
    end
```

| 용어 | 뜻 | 비유 |
| --- | --- | --- |
| 모델 (가중치) | 학습이 끝난 숫자 덩어리 파일. `qwen2.5:7b` 는 약 4.7GB | **WAR 파일** |
| 서빙 서버 | 모델을 올려서 API 로 열어 주는 프로그램. Ollama(개발), vLLM(운영) | **Tomcat** |
| 추론 (inference) | 학습된 모델로 답을 만드는 것. 우리가 하는 건 전부 추론 | 배포된 앱이 요청 처리 |
| 학습 (training) | 모델을 만드는 것. 비싸고, 우리 일이 아니다 | 컴파일 / 빌드 |
| 파라미터 수 (`7b`) | 모델 크기. 70억 개. 클수록 똑똑하지만 무겁고 느리다 | |
| 양자화 (`Q4_K_M`) | 숫자 정밀도를 낮춰 파일을 줄이는 것. 15GB → 4.7GB | 이미지 압축 (JPEG 품질) |
| OpenAI 호환 API | 사실상 표준 API 형식. Ollama, vLLM 모두 제공 | **JDBC 규격** |
| 모델 로딩 / keep_alive | 첫 요청에 모델을 메모리에 올림(느림), 안 쓰면 내림 | JVM 워밍업, 커넥션 풀 유휴 정리 |

왜 자체 LLM 인가: 공공·보안 환경은 질문(개인정보 포함)을 외부로 보낼 수 없다. 대신 **GPU 서버를 직접 운영**해야 한다 → 운영 업무가 생긴다 (15. LLMOps).

```mermaid
flowchart LR
    SVC["AssistantService"] --> IF{{"LlmClient<br/>(인터페이스)"}}
    IF -- "ai.provider=local" --> L["Ollama / vLLM"]
    IF -- "ai.provider=anthropic" --> C["Claude (비교용)"]
```

> 앱은 인터페이스만 알고, 설정 한 줄로 LLM 을 바꾼다 — `DataSource` 뒤에서 MySQL ↔ PostgreSQL 을 바꾸는 것과 같다.

**직접 해 본 결과** (M2 24GB, qwen2.5:7b):

| 확인한 것 | 값 |
| --- | --- |
| 첫 호출 (모델 로딩 포함) | 28.6초 |
| 상담 답변 초안 1건 | 13.6 ~ 29.0초 |
| 실행 위치 | `ollama ps` → `100% GPU`, 메모리 4.6GB |
| 서버를 내렸을 때 앱 응답 | 0.05초 만에 503 |

더 보기: [Ollama 가이드](../docs/ollama.md) · [자체 LLM 문서](../docs/self-hosted-llm.md) · [Spring step01b](../09-backend-integration/spring/support-assistant/steps/step01b-llm-provider.md) · [TIL 2026-12-01](../docs/til/2026-12-01.md)

---

[← 개념 목록](README.md) · [← LLM](01-llm.md) · [LLM · Ollama · LangChain 구분 →](01-2-llm-ollama-langchain.md)
