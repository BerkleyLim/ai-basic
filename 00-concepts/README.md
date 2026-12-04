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
        EMB["임베딩 + 벡터DB 검색"] --> RAG["RAG"]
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
    class MODEL,ENGINE,API,PROMPT,TOKEN,OUT,CLIENT,TOOL,MCP,EMB,RAG,AGENT,EVAL,LLMOPS done
```

초록 = 직접 해 본 것 (2026-12-02 기준: 자체 LLM, LlmClient, Tool Calling, MCP, 임베딩·벡터 검색, RAG, Agent, 평가·가드레일, LLMOps — 전부), 회색 점선 = 앞으로. 진행하면서 색을 바꾼다.

| 층 | 한 줄 요약 | Java/Spring 로 치면 | 개념 번호 |
| --- | --- | --- | --- |
| ① 모델과 서빙 | 모델 파일을 서버에 올려 HTTP API 로 연다 | WAR 를 Tomcat 에 배포 | 1, [1-1](#1-1-모델-서빙과-자체-llm-ollama--vllm) |
| ② 호출 기본 | 프롬프트를 보내고 토큰 단위로 답을 받는다 | REST 호출 + 응답 DTO | 2 ~ 7 |
| ③ 백엔드 기능 | 검색·툴·에이전트로 LLM 이 업무 데이터를 쓰게 한다 | Service / 외부 연동 | 8 ~ 13 |
| ④ 품질과 운영 | 답이 맞는지, 서버가 살아있는지 본다 | 테스트 코드 + 모니터링 | 14, 15 |

---

## 개념 목록

> 각 개념은 **한 줄 정의 + 비유**만 여기 두고, 자세한 설명·그림·실측은 개념별 파일로 나눴다.

## 1. LLM (Large Language Model)

문장을 받으면 "다음에 올 가장 그럴듯한 글자 조각"을 계속 이어 붙이는 프로그램. 백엔드에서 보면 **HTTP API 하나**.

- 비유: 외부 결제 API, 지도 API 처럼 부르는 API (사내에 둘 수도 있다)
- 자세히: [01-llm.md](01-llm.md)

## 1-1. 모델 서빙과 자체 LLM (Ollama / vLLM)

모델 파일을 GPU 메모리에 올려 두고 HTTP API 로 답을 주는 서버를 **직접 띄우는 것**. 개발은 Ollama, 운영은 vLLM.

- 비유: WAR(모델)를 Tomcat(Ollama/vLLM)에 배포
- 상태: ✅ 직접 해 봄
- 자세히: [01-1-model-serving.md](01-1-model-serving.md)

## 1-2. LLM · Ollama · LangChain 구분하기

셋 다 다른 층이다. LLM = 답을 만드는 모델, Ollama = 모델을 띄우는 서버, LangChain = 앱 쪽 호출 라이브러리. **같이 쓰는 것**이지 고르는 게 아니다.

- 비유: WAR / Tomcat / Spring Framework
- 상태: ✅ 직접 비교
- 자세히: [01-2-llm-ollama-langchain.md](01-2-llm-ollama-langchain.md)

## 2. 토큰 (Token)

LLM 이 글자를 세는 단위 (단어도 글자도 아닌 "조각"). 외부 API 는 토큰당 과금, 자체 LLM 은 토큰만큼 GPU 시간.

- 비유: 요청당 과금 대신 글자 조각당 과금
- 상태: ✅ 실측
- 자세히: [02-token.md](02-token.md)

## 3. 컨텍스트 윈도우 (Context Window)

한 번의 요청에서 LLM 이 볼 수 있는 최대 토큰 수. LLM 은 기억이 없어서 매번 이전 대화를 다시 보낸다.

- 비유: Stateless REST API
- 상태: ✅ 실측 (Ollama 4096)
- 자세히: [03-context-window.md](03-context-window.md)

## 4. 프롬프트 / System 프롬프트

LLM 에 보내는 입력 전체. System 프롬프트 = 역할과 규칙, User/Assistant = 대화 기록.

- 비유: 요청 바디 + 공통 설정
- 자세히: [04-prompt.md](04-prompt.md)

## 5. 할루시네이션 (Hallucination)

모르는 것을 그럴듯하게 지어내는 현상. RAG, 출처 표시, 검증, 사람 검토로 줄인다.

- 자세히: [05-hallucination.md](05-hallucination.md)

## 6. 스트리밍 (Streaming)

답이 다 만들어질 때까지 기다리지 않고 **생성되는 대로** 받는 것. 백엔드는 SSE 로 흘려보낸다.

- 비유: chunked 응답 / SSE
- 자세히: [06-streaming.md](06-streaming.md)

## 7. 구조화 출력 (Structured Output)

LLM 답을 자유 텍스트가 아니라 **정해진 JSON 스키마**로 받는 것.

- 비유: 응답에 DTO 강제
- 자세히: [07-structured-output.md](07-structured-output.md)

## 8. 임베딩 (Embedding)

문장을 **숫자 배열(벡터)** 로 바꾼 것. 의미가 비슷하면 벡터도 가깝다. 이 저장소는 로컬 bge-m3.

- 비유: 의미 기반 인덱스 키
- 상태: ✅ 직접 해 봄 (bge-m3, 1024차원)
- 자세히: [08-embedding.md](08-embedding.md)

## 9. 벡터 유사도 / 벡터 DB

벡터끼리 얼마나 가까운지(코사인 유사도) 재고, 가장 가까운 N개를 빠르게 찾는 DB. 이 저장소는 pgvector.

- 비유: `LIKE` 는 글자, 벡터 검색은 의미
- 상태: ✅ 직접 해 봄 (pgvector, 의미 top3 10/10 vs 키워드 1/10)
- 자세히: [09-vector-db.md](09-vector-db.md)

## 10. RAG (Retrieval-Augmented Generation)

검색으로 찾은 문서를 LLM 입력에 보태서 답하게 하는 방식. 모델을 다시 학습시키지 않고 **사내 문서로 답하게** 하는 가장 현실적인 방법.

- 비유: 조회 후 응답 조립
- 상태: ✅ 직접 해 봄 (청킹·하이브리드 검색·출처는 백엔드가·관련 문서 없음 게이트)
- 자세히: [10-rag.md](10-rag.md)

## 11. Tool Calling (Function Calling)

LLM 이 "이 함수를 이 인자로 불러줘" 라고 **요청만** 하고, 실행은 **우리 서버가** 하는 구조.

- 비유: LLM 이 Controller 를 호출하는 클라이언트, 툴 = API 엔드포인트
- 상태: ✅ 직접 해 봄
- 자세히: [11-tool-calling.md](11-tool-calling.md)

## 12. MCP (Model Context Protocol)

Tool Calling 의 툴을 표준 프로토콜로 포장해 **앱 밖의 별도 서버**로 뺀 것. 하나 만들면 Claude Code, Codex, 우리 앱이 다 쓴다.

- 비유: 사내 공통 API 서버 + OpenAPI 같은 표준 규격
- 상태: ✅ 직접 만들고 연결
- 자세히: [12-mcp.md](12-mcp.md)

## 13. Agent (에이전트)

LLM 이 스스로 다음 행동을 정하며 툴을 여러 번 호출하는 구조. 원칙: 워크플로로 되면 워크플로로.

- 비유: LLM 이 짜는 오케스트레이션
- 상태: ✅ 직접 해 봄 (7B 에이전트는 형식 오류·미완료·언어 섞임 → 초안은 워크플로가 맞음)
- 자세히: [13-agent.md](13-agent.md)

## 14. 평가 (Evaluation)

"프롬프트 바꿨더니 좋아졌나?" 를 감이 아니라 **점수로** 확인하는 것.

- 비유: 테스트 코드 / 회귀 테스트
- 상태: ✅ 직접 해 봄 (평가셋으로 회귀·오탐 발견, 가드레일 겹겹이)
- 자세히: [14-evaluation.md](14-evaluation.md)

## 15. LLMOps

LLM 기능을 운영하기 위한 모든 것: 지표, 장애 대응, 모델·프롬프트 교체.

- 비유: DevOps
- 상태: ✅ 직접 해 봄 (지표·대시보드·알림·부하·장애 훈련·모델 교체, 세 언어 헬스체크 live/ready·DB 장애 실측)
- 자세히: [15-llmops.md](15-llmops.md)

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
