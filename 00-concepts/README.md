# 00. 개념 정리

AI 백엔드를 하기 위해 알아야 할 최소한의 개념. 백엔드 개발자 관점의 비유로 정리한다.

> 범례: ✅ 이 저장소에서 **직접 돌려 본 것** · 📝 앞으로 할 것

## 전체 개념도 — 한 장으로 보기

```mermaid
flowchart TB
    subgraph SERVE["① 모델과 서빙 (자체 LLM)"]
        MODEL["모델 파일<br/>qwen2.5:7b<br/>(파라미터, 양자화)"] --> ENGINE["서빙 서버<br/>Ollama(개발) / vLLM(운영)"]
        ENGINE --> API["OpenAI 호환 API<br/>POST /v1/chat/completions"]
    end

    subgraph CALL["② LLM 호출 기본"]
        PROMPT["프롬프트<br/>system + user"] --> TOKEN["토큰 · 컨텍스트 윈도우"]
        TOKEN --> OUT["응답<br/>스트리밍 · 구조화 출력"]
    end

    subgraph APP["③ 백엔드 기능 (Spring)"]
        CLIENT["LlmClient 인터페이스<br/>(LLM 교체 가능)"]
        RAG["RAG<br/>임베딩 + 벡터DB 검색"]
        TOOL["Tool Calling"] --> MCP["MCP<br/>(툴 표준 규격)"]
        AGENT["Agent<br/>(LLM 이 순서 결정)"]
    end

    subgraph OPS["④ 품질과 운영"]
        EVAL["평가 · 가드레일"]
        LLMOPS["LLMOps<br/>지표 · 장애 · 모델 교체"]
    end

    API --> CLIENT
    CLIENT --> PROMPT
    RAG --> PROMPT
    TOOL --> PROMPT
    AGENT --> TOOL
    OUT --> EVAL
    ENGINE -. 모니터링 .-> LLMOPS
    CLIENT -. 로그·지표 .-> LLMOPS

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class MODEL,ENGINE,API,PROMPT,TOKEN,OUT,CLIENT,TOOL,MCP done
    class RAG,AGENT,EVAL,LLMOPS todo
```

초록 = 직접 해 본 것 (2026-12-01 기준: 자체 LLM, LlmClient, Tool Calling, MCP), 회색 점선 = 앞으로. 진행하면서 색을 바꾼다.

| 층 | 한 줄 요약 | Java/Spring 로 치면 | 개념 번호 |
| --- | --- | --- | --- |
| ① 모델과 서빙 | 모델 파일을 서버에 올려 HTTP API 로 연다 | WAR 를 Tomcat 에 배포 | 1, [1-1](#1-1-모델-서빙과-자체-llm-ollama--vllm) |
| ② 호출 기본 | 프롬프트를 보내고 토큰 단위로 답을 받는다 | REST 호출 + 응답 DTO | 2 ~ 7 |
| ③ 백엔드 기능 | 검색·툴·에이전트로 LLM 이 업무 데이터를 쓰게 한다 | Service / 외부 연동 | 8 ~ 13 |
| ④ 품질과 운영 | 답이 맞는지, 서버가 살아있는지 본다 | 테스트 코드 + 모니터링 | 14, 15 |

---

## 1. LLM (Large Language Model)

**한 줄 정의**: 문장을 받으면 "그 다음에 올 가장 그럴듯한 글자 조각"을 계속 이어 붙이는 프로그램.

```
입력: "대한민국의 수도는"
LLM:  "대한민국의 수도는" → " 서울" → "입니다" → "." → (끝)
```

- 생각하는 것처럼 보이지만 본질은 **다음 토큰 예측**을 엄청나게 잘하는 것.
- 그래서 학습 데이터에 없는 최신 정보, 우리 회사 내부 문서는 **모른다** → RAG 가 필요한 이유.
- 백엔드 관점: **HTTP API 하나**. 텍스트를 보내면 텍스트가 돌아온다. 결제 API, 지도 API 와 다를 게 없다.
  - 그 API 가 외부(Claude, GPT)에 있을 수도 있고, **사내 서버(자체 LLM)** 에 있을 수도 있다. 이 저장소는 **자체 LLM 이 기본** → 바로 아래 1-1.

## 1-1. 모델 서빙과 자체 LLM (Ollama / vLLM)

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

더 보기: [Ollama 가이드](../docs/ollama.md) · [자체 LLM 문서](../docs/self-hosted-llm.md) · [Spring step01b](../spring-support-assistant/steps/step01b-llm-provider.md) · [TIL 2026-12-01](../docs/til/2026-12-01.md)

## 1-2. LLM · Ollama · LangChain 구분하기

> 자주 헷갈리는 것: "Ollama 랑 LangChain 은 같은 LLM 인가?" → **아니다. 셋 다 다른 층이다.**

```mermaid
flowchart LR
    subgraph A["우리 앱"]
        LC["LangChain<br/>(또는 직접 구현,<br/>Spring AI)"]
    end
    LC -- "HTTP 호출" --> OL["Ollama / vLLM<br/>(서빙 서버)"]
    OL -- "모델 실행" --> M["LLM<br/>qwen2.5:7b"]
```

| | 정체 | 답을 만드나? | 비유 |
| --- | --- | --- | --- |
| LLM (qwen2.5, Claude, GPT) | 모델 | **예** | WAR (비즈니스 로직) |
| Ollama, vLLM | 모델을 띄우는 서버 | 아니오 | Tomcat |
| LangChain, LlamaIndex, Spring AI | 앱 쪽 호출 라이브러리 | 아니오 | Spring Framework, JdbcTemplate |

- LangChain 코드가 Ollama 서버를 부르고, Ollama 가 qwen 모델을 돌린다 → **같이 쓰는 것**이지 고르는 게 아니다.
- 이 저장소에서 LangChain 자리는 지금 **직접 짠 코드** (`LlmClient`, 툴 루프) 가 맡고 있다.
- ✅ 같은 툴 호출을 직접 구현 vs LangChain 으로 돌려 비교: [LangChain 문서](../docs/langchain.md)

## 2. 토큰 (Token)

LLM 이 글자를 세는 단위. 단어도 글자도 아닌 "조각".

- 영어는 대략 1 단어 ≈ 1~1.3 토큰, 한국어는 같은 의미를 표현할 때 토큰을 더 쓰는 편.
- 외부 API: **비용 = 입력 토큰 + 출력 토큰** 으로 계산된다. (출력이 보통 몇 배 비쌈)
- 자체 LLM: 토큰당 요금은 없다. 대신 토큰이 많을수록 **느려지고 GPU 를 오래 쓴다** → 비용이 "GPU 용량" 으로 바뀐다.
- 코드에서는 Claude `usage.input_tokens / output_tokens`, OpenAI 호환 `usage.prompt_tokens / completion_tokens` 로 확인.
- ✅ 실측: 상담 문의 1건 = 입력 약 170 토큰, 출력 170 ~ 240 토큰.

> 비유: 클라우드의 "요청당 과금" 대신 **글자 조각당 과금**. 자체 LLM 에선 **글자 조각당 서버 시간**.

## 3. 컨텍스트 윈도우 (Context Window)

LLM 이 한 번의 요청에서 볼 수 있는 최대 토큰 수 (입력 + 출력).

- LLM 은 **기억이 없다(stateless)**. 대화가 이어지는 것처럼 보이는 건, 매 요청마다 **이전 대화 전체를 다시 보내기** 때문.
- 대화가 길어질수록 매 요청의 입력 토큰이 커진다 → 비용 증가.

> 비유: **Stateless REST API**. 세션이 없어서 클라이언트가 매번 필요한 상태를 전부 실어 보내는 것과 같다.

- ✅ 실측 주의: `qwen2.5:7b` 모델은 32,768 토큰까지 되지만, Ollama 가 이 PC 에서 실제로 잡은 건 **4,096** (`ollama ps` 의 CONTEXT). 넘치면 **앞부분이 조용히 잘린다** → RAG 에서 문서를 많이 넣을 때 확인할 것.

## 4. 프롬프트 / System 프롬프트

- **프롬프트**: LLM 에 보내는 입력 전체.
- **System 프롬프트**: "너는 어떤 역할이고 어떻게 답해야 한다" 같은 규칙. 사용자 메시지보다 앞에 고정으로 붙는다.
- **User / Assistant 메시지**: 사용자 발화와 LLM 응답. 이 둘이 번갈아 쌓이는 게 대화 기록.

```python
system="너는 고객지원 상담원을 돕는 어시스턴트야."
messages=[
    {"role": "user", "content": "환불 규정 알려줘"},
    {"role": "assistant", "content": "구매 후 7일 이내..."},
    {"role": "user", "content": "그럼 8일째면?"},   # ← 이전 대화를 같이 보내야 문맥을 안다
]
```

## 5. 할루시네이션 (Hallucination)

LLM 이 **모르는 것을 그럴듯하게 지어내는 현상**. "다음 토큰 예측기" 라서 생기는 본질적인 문제.

대응 방법:
- **RAG**: 답에 필요한 문서를 같이 넣어주고 "이 문서에 근거해서만 답해" 라고 지시
- **출처 표시**: 어떤 문서를 보고 답했는지 같이 보여줘서 사람이 검증
- **구조화 출력 + 검증**: 정해진 형식으로 받고 코드로 검증
- **사람 검토**: 최종 답변은 상담원이 확인 후 발송 (→ [고객지원 예시](../docs/notes/rag-support-assistant.md))

## 6. 스트리밍 (Streaming)

LLM 은 답변을 토큰 단위로 생성한다. 다 만들어질 때까지 기다리지 않고 **생성되는 대로 바로 받는 것**.

- 긴 답변도 사용자는 1초 안에 첫 글자를 본다 (ChatGPT 처럼 타이핑되는 효과).
- 백엔드에서는 SSE(Server-Sent Events) 나 chunked 응답으로 프론트에 흘려보낸다.

## 7. 구조화 출력 (Structured Output)

LLM 답을 자유 텍스트가 아니라 **정해진 JSON 스키마**로 받는 것.

- 백엔드에서 결과를 DB 에 저장하거나 다른 API 로 넘기려면 필수.
- Python 에서는 Pydantic 모델(= Java 의 DTO)을 넘기면 그 형식으로 받는다.

> 비유: LLM 응답에 **DTO 를 강제**하는 것.

## 8. 임베딩 (Embedding)

문장을 **숫자 배열(벡터)** 로 바꾼 것. 의미가 비슷한 문장은 비슷한 숫자 배열이 된다.

```
"환불하고 싶어요"      → [0.12, -0.83, 0.45, ...]  (예: 1024개 숫자)
"돈 돌려받고 싶습니다"  → [0.11, -0.80, 0.47, ...]  ← 단어는 달라도 벡터가 가까움
"배송 언제 와요?"      → [-0.60, 0.22, 0.05, ...]  ← 멀리 떨어짐
```

- 임베딩은 **임베딩 전용 모델** 로 만든다 (채팅 LLM 과 별개). 이 저장소는 자체 서버에서 도는 **bge-m3** (Ollama) 를 쓴다. 외부 API 로는 Voyage AI, OpenAI embeddings 등이 있다.
- **문서와 질문은 반드시 같은 임베딩 모델**로 만들어야 비교가 된다.

## 9. 벡터 유사도 / 벡터 DB

- **코사인 유사도**: 두 벡터가 같은 방향을 가리키는 정도 (1 에 가까울수록 비슷).
- **벡터 DB**: 벡터를 저장하고 "이 벡터와 가장 가까운 N개" 를 빠르게 찾아주는 DB.
  - **pgvector**: PostgreSQL 확장. 기존 DB 그대로 쓰면서 벡터 컬럼 추가.
  - **Qdrant**: 벡터 검색 전용 DB. 검색 부하가 커지면 고려.

> 비유: 일반 DB 의 `WHERE title LIKE '%환불%'` 는 **글자**가 같은 걸 찾고,
> 벡터 검색의 `ORDER BY embedding <=> 질문벡터` 는 **의미**가 같은 걸 찾는다.

자세한 DB 선택 기준은 [AI 프로젝트 DB 노트](../docs/notes/ai-project-db.md).

## 10. RAG (Retrieval-Augmented Generation)

**검색(Retrieval)으로 찾은 문서를 LLM 입력에 보태서(Augmented) 답을 생성(Generation)** 하는 방식.

```
[문서 등록 - 미리]
  문서 → 조각(청크)으로 분할 → 각 조각 임베딩 → 벡터 DB 저장

[질문 처리 - 요청마다]
  질문 → 임베딩 → 벡터 DB 에서 비슷한 조각 N개 검색
       → "다음 문서를 참고해서 답해: [조각들] 질문: ..." 를 LLM 에 전달
       → 답변 + 출처 반환
```

- LLM 을 재학습시키지 않고도 **우리 회사 문서로 답하게** 만드는 가장 현실적인 방법.
- 실무 설계 예시: [고객지원 문서검색 노트](../docs/notes/rag-support-assistant.md)

## 11. Tool Calling (Function Calling)

> ✅ 직접 해 봄 (2026-12-01, Ollama qwen2.5:7b) → [02 단계](../02-tool-calling-mcp/README.md)

LLM 이 **"이 함수를 이런 인자로 호출해줘"** 라고 요청하고, 실제 실행은 **우리 서버가** 하는 구조.

```
사용자: "주문 1234 배송 상태 알려줘"
LLM:    → tool_use: get_order_status(order_id=1234)   ← LLM 은 요청만 함
서버:   → DB 조회 실행 → 결과 {"status": "배송중"}을 LLM 에 다시 전달
LLM:    → "주문 1234는 현재 배송중입니다."
```

- LLM 은 DB 에 직접 접근하지 않는다. **우리 코드가 실행 권한을 쥐고 있다** → 보안/권한 제어 가능.

> 비유: LLM 이 **Controller 를 호출하는 클라이언트**가 되고, 툴 = API 엔드포인트.

- ✅ 실측: "김민수 고객 주문 배송 상태" → 모델이 `get_customer_orders("김민수")` 를 골라 호출 → 정확히 답함.
- ⚠️ 7B 모델은 **두 단계 이상**(문의 조회 → 그 고객의 주문 조회) 을 잘 못 이었다 → 툴을 업무 단위로 묶거나 더 큰 모델.

## 12. MCP (Model Context Protocol)

> ✅ 직접 만들고 연결해 봄 (2026-12-01) → [02 단계](../02-tool-calling-mcp/README.md)

Tool Calling 의 툴을 **표준 프로토콜로 포장**해서 **앱 밖의 별도 서버**로 뺀 것.

```mermaid
flowchart LR
    subgraph C["MCP 클라이언트 (LLM 을 가진 쪽)"]
        A1["우리 앱 + Ollama"]
        A2["Claude Code"]
        A3["Codex"]
    end
    S["MCP 서버<br/>support<br/>(문의·주문 조회 툴 4개)"]
    A1 --> S
    A2 --> S
    A3 --> S
    S --> DB[("업무 데이터")]
```

- 툴을 MCP 서버로 한 번 만들어두면, Claude Code / Codex / 우리 앱 어디서든 연결해서 쓸 수 있다.
- 툴 정의(이름, 설명, 입력 스키마)와 호출 방식(`tools/list`, `tools/call`)이 표준화되어 있다.
- 폐쇄망에서는 Claude Code 를 못 쓰므로 **우리 앱이 MCP 클라이언트**가 되고 사내 LLM 이 툴을 고른다.

> 비유: 각 앱마다 따로 만들던 연동을 **USB 규격**처럼 통일한 것. 또는 툴 버전의 **OpenAPI 스펙 + 표준 서버**.

## 13. Agent (에이전트)

LLM 이 **스스로 다음 행동을 결정하며** 툴을 여러 번 호출해 목표를 달성하는 구조.

- **워크플로**: 순서를 **코드가** 정한다. (검색 → LLM → 응답) — 예측 가능, 대부분 이걸로 충분.
- **에이전트**: 순서를 **LLM 이** 정한다. (필요하면 검색하고, 부족하면 또 검색하고...) — 유연하지만 비용/예측 어려움.

> 원칙: **워크플로로 되면 워크플로로**. 에이전트는 진짜 필요할 때만.

## 14. 평가 (Evaluation)

"프롬프트 바꿨더니 더 좋아졌나?" 를 감이 아니라 **점수로** 확인하는 것.

- 질문 + 기대 답변 세트(평가셋)를 만들어두고, 변경할 때마다 돌려서 비교.
> 비유: LLM 기능의 **테스트 코드 / 회귀 테스트**.

## 15. LLMOps

LLM 기능을 **운영**하기 위한 모든 것. 기존 DevOps/백엔드 운영 지식의 연장선.

- 로깅/트레이싱 (어떤 프롬프트에 어떤 답이 나왔나)
- 비용 모니터링, 캐싱, rate limit 대응
- 프롬프트 버전 관리, 배포

---

## 한 장 요약

| 개념 | 해결하는 문제 | 백엔드 비유 |
| --- | --- | --- |
| LLM API | 텍스트 이해/생성 | HTTP API 호출 |
| 모델 서빙 (자체 LLM) ✅ | 데이터를 밖으로 안 보내고 LLM 사용 | WAR 를 Tomcat 에 배포 |
| LlmClient ✅ | LLM 교체 | JDBC `DataSource` |
| 구조화 출력 | 결과를 코드에서 쓰기 | 응답 DTO |
| 임베딩 + 벡터DB | 의미로 검색 | 의미 기반 인덱스 |
| RAG | 모르는 정보(사내 문서) | 조회 후 응답 조립 |
| Tool Calling ✅ | LLM 이 시스템 기능 사용 | LLM 이 호출하는 API |
| MCP ✅ | 툴 재사용 / 표준화 | 툴 연동 표준 규격 (사내 공통 API 서버) |
| LangChain | LLM 호출 코드 줄이기 (LLM 아님) | Spring Framework / JdbcTemplate |
| Agent | 여러 단계 작업 자동화 | LLM 이 짜는 오케스트레이션 |
| 평가 | 품질 확인 | 테스트 코드 |
| LLMOps | 운영 | DevOps |
