# Spring 완성본 — support-assistant (09 백엔드 연동 · Spring)

**기존 Spring Boot 서비스에 AI 기능을 단계별로 붙여보는 연습 프로젝트.**

"고객 문의 관리" 라는 평범한 백엔드 서비스(step00)에서 시작해서,
LLM → 스트리밍 → 구조화 출력 → Tool Calling → MCP → RAG → 평가 → 운영 순서로 하나씩 붙인다.

설계 기반: [고객지원 앱에 AI 문서 검색 붙이기](../../../docs/notes/rag-support-assistant.md)

## 실습 시나리오 (노트 인용)

이 프로젝트의 모든 step 은 손으로 정리한 고객지원 노트의 시나리오를 그대로 따른다.

> 상담원이 문의 화면에서 **"답변 초안 만들기"** 를 누르면, 백엔드가 문의 내용과 관련 FAQ 를 가져와
> **"초안과 참고 문서"** 를 돌려주는 기능으로 붙이는 게 좋음
> — [노트: 멀티 스키마 구성](../../../docs/notes/rag-support-assistant.md#멀티-스키마-구성)

> 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
> — [노트: 결론](../../../docs/notes/rag-support-assistant.md#결론)

step01 에서는 "문서 검색" 없이 LLM 호출만 하고, step06~07 에서 노트의 완성형(문서 검색 + 출처)에 도달한다.

## 설계도

### 최종 목표 아키텍처 (step09 완료 시)

노트의 [전체 아키텍처](../../../docs/notes/rag-support-assistant.md#전체-아키텍처)를 이 프로젝트의 클래스 이름으로 옮겼다. 초록색은 완료, 회색은 예정.

```mermaid
flowchart LR
    UI["상담원 화면<br/>답변 초안 만들기"]
    CC["Claude Code / Desktop"]

    subgraph APP["Spring Boot 앱 (:8090)"]
        TC["TicketController<br/>step00"]
        TS["TicketService<br/>step00"]
        AC["AssistantController<br/>step01"]
        AS["AssistantService<br/>step01 (노트의 SupportAssistantService)"]
        OT["주문 조회 툴<br/>step04"]
        MCP["MCP 서버<br/>step05"]
        ING["문서 등록<br/>step06"]
        RET["권한 필터 검색<br/>step07"]
    end

    subgraph DB["PostgreSQL (:5433) — DB 하나, 연결 풀 하나"]
        T[("support.ticket")]
        R[("support.document<br/>support.document_chunk + pgvector")]
    end

    LLM["LLM<br/>(Anthropic 또는 자체 LLM)"]
    EMB["임베딩 API"]
    RD[("Redis 캐시<br/>(설계만, 구현 예정)")]
    OPS["지표 · 헬스체크 · 로그<br/>step09"]

    UI --> TC --> TS --> T
    UI -- 문의 ID --> AC --> AS
    AS -- 문의 조회 --> TS
    AS -- 초안 생성 --> LLM
    AS --> OT
    AS --> RET -- 접근 가능한 조각만 --> R
    RET -- 질문 벡터화 --> EMB
    ING -- 조각 벡터화 --> EMB
    ING -- 저장 --> R
    CC --> MCP --> TS
    AS -.-> RD
    AS --> OPS

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class TC,TS,AC,AS,T,LLM,OT,MCP,ING,R,EMB,RET,OPS done
    class RD todo
```

### 노트 → 코드 대응

| 노트 | 이 프로젝트 |
| --- | --- |
| `POST /assistant/ask` | `POST /assistant/tickets/{id}/draft` (문의 ID 기반 초안) |
| SupportAssistantService | `assistant/AssistantService` |
| Controller / Service / Repository 역할 분리 | `AssistantController` / `AssistantService` / (step07) `rag/search/DocumentRetriever` (JdbcTemplate) |
| `support.ticket` | `ticket/Ticket` 엔티티 |
| `rag.documents`, `rag.chunks` | step06: `support.document`, `support.document_chunk` (Python 04 의 `rag.*` 와 안 섞이게 이 앱 스키마에) |
| 출처는 백엔드가 검색 결과로 구성 | step07 `DraftResponse.sources` (검색 결과의 제목·섹션·sourceUri, LLM 출력에서 뽑지 않음) |
| 권한 필터 (`access_role`) | step07 검색 SQL 의 `WHERE d.access_role = ANY(?)`. 고객용 초안 근거는 agent 문서만, 내부 문서는 admin 요청 때 `internalRefs` 로만 |
| "자동 발송이 아니라 초안" | step08 `assistant/guardrail/` — 위반이 있어도 막지 않고 `needsReview`·`violations` 로 상담원 검토. 평가셋 `eval/eval_set.jsonl` + `src/eval` 실행기 |
| (07 운영) 지표 · 헬스체크 | step09 `ops/` — `/actuator/prometheus` (지표 이름은 08 Python 과 같음), `/health/ready`·`/health/live` (Node·Python 과 같은 경로·JSON), 구조화 로그 `draft_result {...}` |
| 오브젝트 스토리지 (원본 PDF) | 생략 (연습에서는 Markdown 텍스트만 등록) |

### 패키지 의존 방향

```mermaid
flowchart TB
    assistant["assistant/<br/>AI 기능"] --> ticket["ticket/<br/>기존 서비스"]
    assistant --> ai["ai/<br/>LLM 클라이언트 설정"]
    rag["rag/ (step06~)<br/>문서 등록 · 검색"]
    assistant --> rag
    common["common/<br/>예외 처리"]
```

- 화살표는 한 방향만. **`ticket` 은 `assistant` 를 모른다** → AI 기능을 통째로 빼도 기존 서비스는 그대로 동작.

> 다이어그램이 코드로 보이면: GitHub 에서는 자동으로 그려진다. VS Code 미리보기는 확장 **Markdown Preview Mermaid Support** (`bierner.markdown-mermaid`) 설치 필요.

## 진행 방식

```
Python 코스 (개념/원리)            Spring 프로젝트 (실무 적용)
01-llm-api          ──────────▶   step01 ~ step03
02-tool-calling-mcp ──────────▶   step04 ~ step05
03-embedding-vectordb ────────▶   step06
04-rag              ──────────▶   step07
06-eval-guardrail   ──────────▶   step08
07-llmops           ──────────▶   step09
```

Python 단계에서 원리를 익히고 → 같은 기능을 Spring 프로젝트에 붙인다.
각 step 문서에 **왜 / 무엇을 / 어떻게 / 확인 방법 / 실습 과제**를 정리한다.

## Steps

> 완성본은 여기, 단계별 연습(TODO + 테스트 채점)은 [`spring/practice/`](../practice/README.md). step 03 이후는 [08 통합 설계서](../../../08-integration/DESIGN.md) 기준으로 붙인다 (Python 01~08 에서 찾은 사고·교훈 반영).

| Step | 붙이는 기능 | 핵심 개념 | 노트 근거 | 상태 |
| --- | --- | --- | --- | --- |
| [00](steps/step00-base-service.md) | 기존 서비스: 문의 CRUD | Spring Boot + JPA + PostgreSQL (AI 없음) | `support.ticket`, 멀티 스키마 | ✅ |
| [01](steps/step01-llm-draft.md) | 상담원 "답변 초안 만들기" | LLM API 호출, 트랜잭션 분리, 에러 처리 | "답변 초안 만들기" 버튼 | ✅ |
| [01b](steps/step01b-llm-provider.md) | **LLM 교체 구조** (자체 LLM 기본 ↔ Claude) | `LlmClient` 인터페이스, Ollama(OpenAI 호환) 어댑터, `ai.provider` 설정 | (보충) 공공기관 환경 | ✅ |
| [02](steps/step02-sse-streaming.md) | 초안 스트리밍 | SSE (`SseEmitter`), 가상 스레드, TTFT 로그 · 실습: [연습장 step02](../practice/README.md) | 상담원 화면 UX | ✅ |
| [03](steps/step03-classification.md) | 문의 자동 분류 (카테고리, 긴급도) | 구조화 출력(JSON 스키마) → 검증 → 옆 테이블 저장, `TransactionTemplate` · 실습: [연습장 step03](../practice/README.md) | (보충) 평가셋 | ✅ |
| [04](steps/step04-order-facts.md) | 주문 조회를 붙인 정확한 초안 | **워크플로**(Tool Calling 대신, 05 실측 근거) + **업무 규칙은 코드**(`OrderFacts`, `Clock`) · 실습: [연습장 step04](../practice/README.md) | "문의 조회"를 툴로 → 워크플로로 변경 | ✅ |
| [05](steps/step05-mcp-server.md) | 이 앱의 조회 기능을 MCP 서버로 노출 | Spring AI MCP Server (`@McpTool`, Streamable HTTP `/mcp`), 기존 Service 재사용, 조회 전용 · Claude Code 연결 확인 | "문의 조회 / 문서 검색"을 툴로 | ✅ |
| [06](steps/step06-document-ingest.md) | FAQ·규정 문서 등록 | 청킹(`MarkdownChunker`, 04 와 글자까지 같게) → 임베딩(`EmbeddingClient`, bge-m3, 트랜잭션 밖) → pgvector (`support.document_chunk`, JdbcTemplate) · 실습: [연습장 step06](../practice/README.md) | "문서 등록은 별도", `rag.chunks` | ✅ |
| [07](steps/step07-rag-draft.md) | 문서 검색 기반 초안 + 출처 | 하이브리드 검색(벡터 + 키워드, RRF) · **권한 필터는 검색 SQL** · 검색어 = 문의 + 주문 상태 · **출처는 백엔드가** 검색 결과로 · 0건이면 LLM 안 부름 · 실습: [연습장 step07](../practice/README.md) | 결론 · 아키텍처 1~3번 | ✅ |
| [08](steps/step08-eval-guardrail.md) | 초안 품질 평가, 인젝션 방어 | 입력 가드레일(개인정보 가림·인젝션 표시) · 관련성 문턱(유사도 0.55) · 출력 가드레일 6규칙 → `needsReview` (막지 않고 검토 표시) · 평가셋 12문항을 **실행 중인 앱에 HTTP 로** (`./gradlew evalRun`, 여러 번 돌려 통과 비율) · 실습: [연습장 step08](../practice/README.md) | "자동 발송이 아니라 초안", 프롬프트 예시 | ✅ |
| [09](steps/step09-ops.md) | 운영 | Prometheus 지표 (Actuator + Micrometer, **08 과 같은 이름·라벨·버킷**, 기동 시 라벨 0) · 헬스체크 (`/health/ready` 의존성 실제 확인 ≠ `/health/live`, Actuator liveness/readiness 그룹) · 본문 없는 구조화 로그 · Docker (멀티 스테이지, non-root) · 장애 훈련 · 실습: [연습장 step09](../practice/README.md) | 연결 풀 하나 · 캐시 ([DB 노트](../../../docs/notes/ai-project-db.md)) — Redis 캐시는 아직 | ✅ |

## 프론트 트랙 (상담원 화면)

최종 목표는 **실제 서비스의 백엔드 + 프론트에 AI 기능을 붙이는 것**이다. 그래서 백엔드 step 과 같이 상담원 화면도 키워간다.
위치: `support-frontend/` (React + Vite + TypeScript, step02 에서 생성 예정) · 가이드: [프론트엔드 연동](../../../docs/integration-frontend.md)

| 백엔드 step | 화면에 추가 | 상태 |
| --- | --- | --- |
| 00~01 | 문의 목록/상세, "답변 초안 만들기" 버튼, 수정 가능한 초안, 답변 등록 | 📝 |
| 02 | 초안이 글자 단위로 흘러나옴, 취소 버튼 | 📝 |
| 03 | 카테고리/긴급도 배지, 필터 | 📝 |
| 04 | "주문 조회 중..." 진행 상태 | 📝 |
| 07 | 초안 아래 참고 문서(출처) 목록 | 📝 |
| 08 | 👍/👎 피드백, 수정본 저장 → 평가 데이터 | 📝 |

> 프론트는 LLM 을 직접 부르지 않는다. 항상 Spring API 만 호출한다 (API 키, 권한, 비용 통제).

## 실행

```bash
# 1. 저장소 루트에서 DB 실행
docker compose up -d --wait

# 2. API 키 (저장소 루트의 .env 를 자동으로 읽음)
#    ANTHROPIC_API_KEY=sk-ant-...

# 3. 앱 실행 (이 폴더에서)
cd 09-backend-integration/spring/support-assistant
./gradlew bootRun
```

- 앱: http://localhost:8090
- (step09) 지표 http://localhost:8090/actuator/prometheus · 헬스 http://localhost:8090/health/ready (`/health/live`, `/actuator/health/readiness`)
- (step09) Docker: `docker build -t support-assistant-spring:step09 .` → `docker run --rm -p 8090:8090 --add-host=host.docker.internal:host-gateway support-assistant-spring:step09` (호스트 DB 5433·Ollama 사용, [step09](steps/step09-ops.md))
- DB: `localhost:5433` (user/pw `ai`/`ai`, DB `ai_basic`) — 로컬 PostgreSQL(5432) 과 충돌 피하려고 5433
- IntelliJ 로 열 때는 `09-backend-integration/spring/support-assistant` 폴더를 프로젝트로 열고, JDK 21 선택

## 구조

```
src/main/java/com/example/assistant/
├── ticket/       기존 서비스 (step00) — AI 와 무관, 건드리지 않음
├── ai/           LLM 클라이언트 설정 (step01~)
├── assistant/    AI 기능 (step01~) — 기존 서비스 "옆에" 붙인다. guardrail/ 입력·출력 검사 (step08)
├── rag/          문서 등록 (step06~): chunk/ 청커, embedding/ 임베딩 클라이언트, document/ 등록 API·저장, search/ 검색(step07)
├── ops/          운영 (step09): 지표 AssistantMetrics · DraftMonitor(지표+구조화 로그) · health/ 헬스체크
└── common/       예외 처리
src/eval/java/…/eval/   평가 실행기 (step08, 앱 jar·test 에 안 들어감 → ./gradlew evalRun)
eval/eval_set.jsonl     평가셋 12문항 (eval/reports/ 는 커밋 안 함)
```

> 핵심 원칙: **기존 코드(`ticket/`)는 최대한 건드리지 않고**, AI 기능은 `assistant/` 에 추가한다.
> 실무에서도 AI 를 붙일 때 기존 도메인을 흔들지 않는 게 안전하다.

## 기술 스택

Java 21 · Spring Boot 4.2 · Spring Data JPA · PostgreSQL 17 + pgvector · Anthropic Java SDK 3.14 · Ollama (자체 LLM, step01b~) · Actuator + Micrometer Prometheus (step09) · Docker (eclipse-temurin 21 JRE alpine)
