# 로드맵

목표: **기존 백엔드 시스템에 AI 기능을 붙일 수 있는 AI 백엔드 엔지니어**.
모델을 직접 만드는 연구자가 아니라, LLM을 "외부 API + DB + 서비스 로직"으로 다루는 사람.

> 원칙
> - 제로 베이스에서 시작하지만 이론은 **필요한 만큼만**. 손으로 돌려보며 이해한다.
> - 단계마다 "동작하는 코드 + 문서" 를 남긴다.
> - 이미 아는 것(서버, DB, API, Docker)은 다시 공부하지 않고 **AI와 연결하는 부분**에 집중한다.
> - 실습 예제는 **고객지원 시나리오**(문의, 주문, FAQ)로 통일한다. 손으로 정리한 [고객지원 노트](notes/rag-support-assistant.md)를 인용하면서 진행한다.

## 전체 흐름

```mermaid
flowchart LR
    C[00 개념] --> A[01 LLM API]
    A --> T[02 Tool Calling / MCP]
    A --> E[03 임베딩 / 벡터DB]
    E --> R[04 RAG]
    T --> AG[05 Agent]
    R --> AG
    R --> EV[06 평가 / 가드레일]
    AG --> EV
    EV --> O[07 LLMOps]
    O --> P[실전: 고객지원 AI 어시스턴트]
```

## 단계별 상세

### 00. 개념 잡기 (`00-concepts/`)
LLM을 쓰기 전에 알아야 할 최소한의 단어들.

- LLM이 하는 일: "다음 토큰 예측기"
- 토큰, 컨텍스트 윈도우, 비용 구조
- 임베딩과 벡터 유사도
- 할루시네이션(그럴듯한 거짓말)과 그 대응
- RAG / Tool Calling / MCP / Agent 가 각각 무엇을 해결하는지

**완료 기준**: 용어집([00-concepts/README.md](../00-concepts/README.md))을 남에게 설명할 수 있다.

### 01. LLM API (`01-llm-api/`) ✅ 코드 작성
- API 호출, system 프롬프트, 토큰 사용량 확인
- 스트리밍 (채팅 UI)
- 구조화 출력 (JSON / Pydantic)
- FastAPI 엔드포인트로 감싸기
- **추가로 볼 것**: 멀티턴 대화(대화 기록을 매번 다시 보내는 구조), 에러 처리와 재시도(429, 5xx), 타임아웃

**완료 기준**: `/chat`, `/chat/stream` 을 직접 호출해서 응답을 받는다.

### 02. Tool Calling / MCP (`02-tool-calling-mcp/`)
LLM이 "내 서버의 함수"를 호출하게 만드는 방법.

- Tool Calling 루프 직접 구현 (LLM이 툴 요청 → 서버가 실행 → 결과 전달 → 반복)
- 툴 설계: 이름, 설명, 입력 스키마가 왜 중요한지
- MCP: 툴을 표준 프로토콜로 노출 → 여러 AI 클라이언트에서 재사용
- MCP 서버 직접 만들기 (예: 사내 DB 조회 툴) → Claude Code / Claude Desktop 에 연결

**완료 기준**: 직접 만든 MCP 서버를 AI 클라이언트에 붙여서 툴이 호출되는 것을 확인.

### 03. 임베딩 / 벡터 DB (`03-embedding-vectordb/`)  ← 추가 단계
RAG 전에 "의미로 검색한다"는 게 뭔지부터.

- 임베딩 API로 문장을 벡터로 바꾸기
- 코사인 유사도로 "비슷한 문장" 찾기 (numpy 로 직접)
- PostgreSQL + pgvector (Docker) 에 저장하고 SQL로 검색
- 인덱스(HNSW)는 왜 필요한가
- pgvector vs Qdrant 언제 무엇을 쓰나 → [notes/ai-project-db.md](notes/ai-project-db.md)

**완료 기준**: 문장 100개를 넣고 질문과 가장 비슷한 5개를 SQL로 뽑는다.

### 04. RAG (`04-rag/`)
"내 문서를 찾아서 답하는 챗봇".

- 문서 등록 파이프라인: 본문 추출 → 청킹(분할) → 임베딩 → 저장
- 질문 처리: 질문 임베딩 → 유사 청크 검색 → LLM에 같이 전달 → 답변 + 출처
- 권한 필터링 (검색 단계에서 "이 사용자가 볼 수 있는 문서"만)
- 품질 올리기: 청크 크기, 하이브리드 검색(키워드 + 벡터), 리랭킹
- 설계 예시 → [notes/rag-support-assistant.md](notes/rag-support-assistant.md)

**완료 기준**: PDF/Markdown 몇 개를 등록하고 `/assistant/ask` 로 출처 포함 답변을 받는다.

### 05. Agent (`05-agent/`)  ← 추가 단계
툴 + RAG 를 LLM이 스스로 골라 쓰는 구조.

- 워크플로(코드가 순서 결정) vs 에이전트(LLM이 순서 결정) 구분
- 언제 에이전트를 쓰고 언제 쓰지 말아야 하나 (대부분은 워크플로로 충분)
- RAG 검색을 툴로 노출 → 에이전트가 필요할 때만 검색
- 무한 루프 방지, 최대 반복 횟수, 사람 승인(human-in-the-loop)

**완료 기준**: "문의 조회 + 문서 검색 + 답변 초안" 을 툴 3개로 처리하는 에이전트.

### 06. 평가 / 가드레일 (`06-eval-guardrail/`)  ← 추가 단계
실무에서 가장 많이 빠뜨리는 부분. "잘 동작하는지 어떻게 아는가".

- 평가셋(질문 + 기대 답변) 만들기, 자동 채점 (규칙 기반 / LLM 채점)
- RAG 평가: 검색이 맞는 문서를 가져왔나 / 답이 문서에 근거했나
- 프롬프트 인젝션: 문서나 사용자 입력 속 "지시문"에 속지 않게
- 개인정보(PII) 마스킹, 출력 검증, 거절(refusal) 처리

**완료 기준**: 평가셋 20개로 프롬프트 변경 전/후 점수를 비교한다.

### 07. LLMOps (`07-llmops/`)
운영 단계. 기존 백엔드 운영 지식이 가장 많이 재활용되는 곳.

- 관측: 요청별 프롬프트/응답/토큰/지연시간 로그, 트레이싱 (Langfuse, OpenTelemetry)
- 비용: 토큰 비용 계산, 프롬프트 캐싱, 모델/effort 선택
- 캐싱: 반복 질문 결과를 Redis에 (→ [notes/ai-project-db.md](notes/ai-project-db.md))
- 안정성: rate limit, 재시도, 타임아웃, 폴백
- 프롬프트 버전 관리, 배포 (Docker Compose: API + Postgres + Redis)
- 문서 등록 같은 무거운 작업은 비동기 큐로

**완료 기준**: 04~05 결과물을 Docker Compose로 띄우고 대시보드에서 요청/비용을 본다.

### 기존 프로젝트에 붙이기 (Java / Node.js)
Python 으로 익힌 내용을 실무 언어로 옮기는 방법. 단계마다 같이 본다.

- SDK 직접 호출 / Python AI 서비스 분리 / MCP 서버 — 세 가지 방법과 선택 기준
- Spring Boot (Service, Controller, SseEmitter), Node.js (Express) 예시
- 트랜잭션 밖에서 LLM 호출, 타임아웃 분리 같은 실무 주의점
- → [integration-java-node.md](integration-java-node.md)

### Spring Boot 실습 프로젝트 (`spring-support-assistant/`)
Python 단계와 **병행**한다. 단계를 하나 끝낼 때마다 같은 기능을 Spring 프로젝트에 붙인다.

| Python 단계 | Spring step |
| --- | --- |
| 01 LLM API | 01 답변 초안 · 02 스트리밍 · 03 자동 분류 |
| 02 Tool Calling / MCP | 04 주문 조회 툴 · 05 MCP 서버 |
| 03 임베딩 / 벡터DB | 06 FAQ 문서 등록 |
| 04 RAG | 07 문서 검색 기반 초안 + 출처 |
| 06 평가 / 가드레일 | 08 품질 평가, 인젝션 방어 |
| 07 LLMOps | 09 비용 로그, 캐시, Docker |

→ [spring-support-assistant/README.md](../spring-support-assistant/README.md)

### 실전 프로젝트 (별도 저장소 예정)
**고객지원 AI 어시스턴트** — 상담원이 "답변 초안 만들기"를 누르면 관련 FAQ를 찾아 초안 + 참고 문서를 돌려주는 기능.
설계는 [notes/rag-support-assistant.md](notes/rag-support-assistant.md) 에 정리.

## 진행 현황

| 단계 | 상태 |
| --- | --- |
| 00 개념 | 문서 작성 |
| 01 LLM API | 예제 + 실습 작성 (API 키 넣고 실행 확인 필요) |
| 02 Tool Calling / MCP | - |
| 03 임베딩 / 벡터DB | - |
| 04 RAG | - |
| 05 Agent | - |
| 06 평가 / 가드레일 | - |
| 07 LLMOps | - |
