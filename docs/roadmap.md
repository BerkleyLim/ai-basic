# 로드맵

목표: **기존 백엔드 시스템에 AI 기능을 붙일 수 있는 AI 백엔드 엔지니어**.
모델을 직접 만드는 연구자가 아니라, LLM을 "외부 API + DB + 서비스 로직"으로 다루는 사람.

> 원칙
> - 제로 베이스에서 시작하지만 이론은 **필요한 만큼만**. 손으로 돌려보며 이해한다.
> - 단계마다 "동작하는 코드 + 문서" 를 남긴다.
> - 이미 아는 것(서버, DB, API, Docker)은 다시 공부하지 않고 **AI와 연결하는 부분**에 집중한다.
> - **자체 LLM 이 기본**: Ollama(개발) / vLLM(운영) 기준으로 만든다. Java 로 만들어도 결국 사내 모델로 AI 가 돌아가야 한다. Claude API 는 비교용.
> - 실습 예제는 **고객지원 시나리오**(문의, 주문, FAQ)로 통일한다. 손으로 정리한 [고객지원 노트](notes/rag-support-assistant.md)를 인용하면서 진행한다.

## 목표 역량과 집중 플랜

목표 역량은 **AI 인프라 운영·유지보수** 수준이다.
범위: AI 인프라 운영, 서비스 성능 관리, 장애 관리, AI/MLOps/데이터 엔지니어링, LLM, RAG, MCP.

여기서 나오는 방향:

1. **자체 LLM 전제**: 공공기관은 외부 LLM API(GPT/Claude/Gemini)를 못 쓰는 경우가 많다 → [자체 LLM 문서](self-hosted-llm.md)
2. **개발보다 운영**: "만드는 법"은 구조를 이해할 만큼만, **모니터링 · 성능 · 장애 대응 · 모델 교체**를 깊게
3. **RAG, MCP 는 운영할 수 있을 만큼 직접 만들어 본다**: 구조를 알아야 장애 원인을 찾는다

### 4주 집중 플랜

| 주차 | 주제 | 할 것 | 산출물 |
| --- | --- | --- | --- |
| 1주 | **AI 도구 세팅** + LLM 기본 + 자체 LLM | [AI 코딩 도구 설정](ai-coding-tools.md) 익히기 (CLAUDE.md/AGENTS.md, 역할 에이전트, Skills, 권한), 00 개념, [Ollama](ollama.md) 설치, 01 LLM API(로컬 모델), Spring `LlmClient` (step01b) | 로컬 모델로 도는 Spring 초안 API |
| 2주 | **MCP: 직접 만들고 실제로 연결** | 02 Tool Calling 루프, Python MCP 서버(문의/주문 조회) → **Claude Code(`.mcp.json`) · Codex(`config.toml`)에 실제 연결**, Spring step04~05 (Spring 앱을 MCP 서버로) | 내가 만든 MCP 서버가 AI 도구에서 호출됨 |
| 3주 | **RAG** (로컬 임베딩) | 03 임베딩(bge-m3) + pgvector, 04 문서 적재 → 검색 → 출처, Spring step06~07 | 로컬 LLM 으로 도는 RAG |
| 4주 | **운영** | 07: Prometheus/Grafana, TTFT·p95 지표, k6 부하 테스트, 장애 재현과 Runbook (`ops-drill` 로 훈련), 모델 교체·롤백, 폐쇄망 반입 | 대시보드 + Runbook 3개 이상 |

뒤로 미루는 것: 05 Agent 심화, 프론트 트랙, 06 평가 심화 (단, 모델 교체 비교용 **작은 평가셋**은 4주차에 포함).

번외: ML/DL 기본기는 [90-extra](../90-extra/README.md) 에 7장(데이터 → ML 기초 → 신경망 → LLM 자원 → 이상 탐지 → 멀티모달 → 종합 실습)으로 따로 둔다. 운영 바로 투입 경로는 04 → 05 → 02(지표) → 07.

### 다음 단계: 목표 범위 대비 빈 곳 (2026-12-06 점검)

00~09 로 **자체 LLM 위에 서비스를 올리고, 지표로 판단하는 것**까지는 했다. AI 플랫폼 엔지니어 기초의 앞 절반이다.
목표 범위(위 7개)와 비교하면 **GPU 서빙·플랫폼·공공 운영 방식** 쪽이 비어 있다.

| 목표 범위 | 한 것 | 빈 곳 |
| --- | --- | --- |
| AI 인프라 운영 | Ollama 운영, compose(앱·DB·모니터링), 폐쇄망 반입 **문서** | vLLM 실제 서빙, GPU 모니터링, 쿠버네티스, 폐쇄망 설치 **리허설** |
| 서비스 성능 관리 | TTFT·p95 지표, k6 부하 (CPU 의 PC 실측) | GPU 에서 동시 요청 처리량, vLLM 튜닝(배치·KV 캐시·메모리 계산), 용량 산정 |
| 장애 관리 | 알림 5개, 장애 훈련, Runbook 5개, 장애 보고서 1개 | GPU·모델 서버 장애(메모리 부족, 모델 로드 실패), 공공 운영 절차(정기 점검·월간 보고·변경 관리) |
| AI/MLOps | 평가셋 v1→v3, 모델 교체 평가(반려 사례) | 모델·프롬프트·평가셋 버전 관리, 배포 전 평가 자동 실행(CI), 카나리 배포·롤백 |
| 데이터 엔지니어링 | 문서 적재·청킹·문서 점검기 | 증분 적재(바뀐 문서만), 재색인, 실패 재시도·비동기 큐, 적재 지표 |
| LLM · RAG · MCP | 세 가지 다 직접 만들고 운영 지표까지 | 여러 팀이 쓰는 **공용 게이트웨이** (인증·팀별 사용량 제한·라우팅·감사 로그) |

추가 플랜 (우선순위 순서. 앞의 4주 플랜 다음, 또는 시간이 나는 대로 끼워 넣는다):

| 순서 | 주제 | 할 것 | 어디서 | 산출물 |
| --- | --- | --- | --- | --- |
| 1 | **vLLM 서빙 + GPU 지표** | Colab T4 에 vLLM 으로 7B(양자화) 띄우기 → 같은 k6 부하로 Ollama 와 처리량·TTFT 비교. `nvidia-smi`·vLLM `/metrics` 로 GPU 메모리·KV 캐시 사용률 보기. 7B 가 GPU 메모리를 얼마나 쓰는지 계산식 | Colab | 비교표 + 메모리 계산 문서 |
| 2 | **공공 운영·유지보수 산출물** | 정기 점검표(일·주·월), 월간 운영 보고서 양식(가용률·p95·장애·변경), 변경 요청서(모델 교체를 예로), 서비스 수준 목표(SLO) 정의. 07 의 지표·Runbook 을 그대로 채워 넣기 | 문서 | 양식 4종 + 채운 예시 |
| 3 | **폐쇄망 설치 리허설** | 인터넷 되는 곳에서 패키지(wheel)·모델·컨테이너 이미지를 묶기 → 네트워크를 끊은 컨테이너에서 설치·기동까지 | Docker (`--network none`) | 반입 목록 + 설치 순서 Runbook |
| 4 | **GPU·모델 서버 장애 훈련** | GPU 메모리 부족, 모델 로드 실패, 긴 컨텍스트로 느려짐, 서버 재시작 중 요청 → 알림·Runbook 추가 (`ops-drill`) | Colab | Runbook 3개 추가 |
| 5 | **공용 게이트웨이** | 앱과 모델 서버 사이에 한 겹: API 키별 사용량 제한, 모델 라우팅(작은 질문은 작은 모델), 요청 감사 로그, 사용량 집계 | 로컬 (Spring 또는 Python) | 게이트웨이 + 지표 |
| 6 | **MLOps 파이프라인** | 모델·프롬프트·평가셋에 버전 붙이기 → 바꾸면 평가 자동 실행 → 기준 미달이면 배포 막기 → 일부 트래픽만 새 모델(카나리) → 롤백 | 로컬 + Colab | 배포 전 평가 스크립트 |
| 7 | **문서 적재 파이프라인** | 바뀐 문서만 다시 적재(해시 비교), 삭제 반영, 실패 재시도, 큐로 비동기, 적재 건수·실패 지표 | 로컬 | 증분 적재 + 지표 |
| 8 | **쿠버네티스 기초** | kind(로컬 쿠버네티스)에 앱·DB·모델 서버 올리기. GPU 노드 배치(GPU Operator)는 개념만 | 로컬 | 매니페스트 + 차이 정리 |

원칙: 1~4 가 운영 투입에 바로 쓰이는 것, 5~8 은 플랫폼으로 넓히는 것. GPU 가 필요한 실측은 이 PC 가 아니라 Colab(또는 GPU 서버)에서 한다.

## 최종 목표: 실제 서비스에 연동

기본기(Python 코스)는 수단이다. 결국 **실제 백엔드(Java, Node.js)와 프론트엔드에** MCP, RAG, LLM 기능을 붙이는 게 목표.

**순서: Python 으로 먼저 → 08 에서 한 번 통합 → Java(Spring) 와 Node.js(TypeScript) 로 옮기기.**
- Python 01~07 은 주제별 **독립** (같은 시나리오·데이터만 공유, 각 폴더만 열어도 돈다)
- 08 은 전부를 **서비스 한 벌로 통합** → 이 설계를 언어만 바꿔서 옮긴다
- Node.js 는 NestJS 가 아니라 **Node.js + TypeScript** (Express 급의 얇은 구성)

```mermaid
flowchart LR
    subgraph L["1. 원리 익히기 (Python)"]
        PY["00~07<br/>주제별 독립"] --> IN["08 통합<br/>서비스 한 벌"]
    end
    subgraph B["2. 실무 언어로 옮기기"]
        SP["Java · Spring Boot<br/>09/spring"]
        ND["Node.js + TypeScript<br/>09/node"]
    end
    subgraph F["3. 화면에서 쓰기"]
        FE["프론트 (React)<br/>상담원 화면"]
    end
    subgraph R["4. 실전"]
        RP["별도 저장소<br/>실제 프로젝트"]
    end
    IN --> SP --> FE
    IN --> ND --> FE
    FE --> RP
    SP -. "MCP 서버" .-> CC["Claude Code / Codex"]
```

| 연동 대상 | 붙이는 것 | 문서 |
| --- | --- | --- |
| Spring Boot | LLM 호출, 스트리밍, 툴, MCP 서버, RAG, 평가, 운영 | [09 · Spring 완성본](../09-backend-integration/spring/support-assistant/README.md) |
| Node.js (TypeScript) | 같은 내용을 Node.js + TypeScript 로 (NestJS 아님) | [integration-java-node.md](integration-java-node.md), [09 · Node](../09-backend-integration/node/README.md) |
| 프론트엔드 | 스트리밍 표시, 출처 표시, 초안 편집, 에러 UX | [integration-frontend.md](integration-frontend.md) |
| AI 클라이언트 | 우리 서비스 기능을 MCP 로 노출 | Spring step05 |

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
    O --> I[08 통합]
    I --> J[Java · Spring]
    I --> N[Node.js · TypeScript]
    J --> P[실전: 고객지원 AI 어시스턴트]
    N --> P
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
- MCP 서버 직접 만들기 (예: 사내 DB 조회 툴) → Claude Code / Codex 에 연결, 그리고 **우리 앱 + 자체 LLM** 에서 사용
- → 결과: [02 README](../02-tool-calling-mcp/README.md), 서버: [02-tool-calling-mcp/mcp_server](../02-tool-calling-mcp/mcp_server/README.md)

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

### 07. LLMOps / AI 인프라 운영 (`07-llmops/`)  ← 우선순위 높음
운영 단계. 기존 백엔드 운영 지식이 가장 많이 재활용되는 곳. 자체 LLM 서빙 모니터링, 성능 지표(TTFT, p95), 장애 대응 Runbook, 모델 교체·롤백, 폐쇄망 반입까지.

- 관측: 요청별 프롬프트/응답/토큰/지연시간 로그, 트레이싱 (Langfuse, OpenTelemetry)
- 비용: 토큰 비용 계산, 프롬프트 캐싱, 모델/effort 선택
- 캐싱: 반복 질문 결과를 Redis에 (→ [notes/ai-project-db.md](notes/ai-project-db.md))
- 안정성: rate limit, 재시도, 타임아웃, 폴백
- 프롬프트 버전 관리, 배포 (Docker Compose: API + Postgres + Redis)
- 문서 등록 같은 무거운 작업은 비동기 큐로

**완료 기준**: 04~05 결과물을 Docker Compose로 띄우고 대시보드에서 요청/비용을 본다.

### 08. 통합 (`08-integration/`)  ← 추가 단계
01~07 을 **고객지원 AI 서비스 한 벌**로 합친다 (FastAPI + 자체 LLM + MCP + RAG + 가드레일 + 지표). 따로 할 때 안 보이던 문제(타임아웃 겹침, 에러 전파, 권한, 지표)를 여기서 본다.

**완료 기준**: `docker compose up` 한 번으로 뜨고, 초안 요청 하나에 검색·툴·LLM·가드레일이 다 돌고, 구성 요소를 하나씩 내렸을 때 동작이 의도대로. → [08-integration](../08-integration/README.md)

### 기존 프로젝트에 붙이기 (Java / Node.js)
Python 으로 익힌 내용을 실무 언어로 옮기는 방법. 단계마다 같이 본다.

- SDK 직접 호출 / Python AI 서비스 분리 / MCP 서버 — 세 가지 방법과 선택 기준
- Spring Boot (Service, Controller, SseEmitter), Node.js (Express) 예시
- 트랜잭션 밖에서 LLM 호출, 타임아웃 분리 같은 실무 주의점
- → [integration-java-node.md](integration-java-node.md)

### 09. 백엔드 연동 — Spring Boot (`09-backend-integration/spring/`)
Python 으로 먼저 익힌 기능을 Java 로 옮긴다 (01b 처럼 단계별로 바로 옮겨도 되고, 08 통합 후 한꺼번에 옮겨도 된다).

| Python 단계 | Spring step |
| --- | --- |
| 01 LLM API | 01 답변 초안 · 02 스트리밍 · 03 자동 분류 |
| 02 Tool Calling / MCP | 04 주문 조회 툴 · 05 MCP 서버 |
| 03 임베딩 / 벡터DB | 06 FAQ 문서 등록 |
| 04 RAG | 07 문서 검색 기반 초안 + 출처 |
| 06 평가 / 가드레일 | 08 품질 평가, 인젝션 방어 |
| 07 LLMOps | 09 비용 로그, 캐시, Docker |

→ [09 Spring 완성본 README](../09-backend-integration/spring/support-assistant/README.md)

### Node.js 실습 프로젝트 (`09-backend-integration/node/`)
같은 기능을 **Node.js + TypeScript** 로 (NestJS 를 쓰지 않는다). `fetch` 로 OpenAI 호환 API 호출, MCP TypeScript SDK 로 MCP 서버/클라이언트, pgvector 는 `pg`. 08 통합 설계를 그대로 옮기는 것이 목표.

### 실전 프로젝트 (별도 저장소 예정)
**고객지원 AI 어시스턴트** — 상담원이 "답변 초안 만들기"를 누르면 관련 FAQ를 찾아 초안 + 참고 문서를 돌려주는 기능.
설계는 [notes/rag-support-assistant.md](notes/rag-support-assistant.md) 에 정리.

## 진행 현황

| 단계 | 상태 |
| --- | --- |
| 00 개념 | 문서 작성 |
| 01 LLM API | 예제 + 실습 작성. `05_local_llm.py` (Ollama) 실행 확인 ✅, Claude 예제는 API 키 필요 |
| Spring step01b | 자체 LLM(Ollama qwen2.5:7b) 으로 초안 API 실행 확인 ✅ |
| Spring step02 | SSE 스트리밍(가상 스레드, TTFT 로그) ✅ + 연습장 step02 (테스트 채점) ✅ (2026-12-02) |
| Spring step03 | 문의 자동 분류 (JSON 스키마 구조화 출력, 검증, 옆 테이블) ✅ + 연습장 step03 ✅ (2026-12-03) |
| 09 구조 | Spring 을 `09-backend-integration/spring/` 아래로 (완성본 `support-assistant/`, 연습장 `practice/`), Node 는 `09-backend-integration/node/` (2026-12-03) |
| 02 Tool Calling / MCP | 툴 루프·MCP 클라이언트·LangChain 비교 (Ollama) ✅, MCP 서버 독립 프로젝트(stdio/HTTP) ✅, Claude Code · Codex 연결 확인 ✅ |
| 03 임베딩 / 벡터DB | bge-m3(Ollama) + pgvector 예제·실습 ✅, 의미 검색 top3 10/10 vs 키워드 1/10, 권한 필터 SQL ✅ (2026-12-02) |
| 04 RAG | 청킹·등록·하이브리드 검색(RRF)·권한 필터·답변+출처·`/assistant/ask` ✅, 2025→2026 변화 정리 ✅ (2026-12-02) |
| 05 Agent | 워크플로 vs 에이전트 실측, Agentic RAG(검색=툴), 한도·형식 오류 감지, 사람 승인·감사 로그 ✅ (2026-12-02) |
| 06 평가 / 가드레일 | 평가셋 10문항 v1→v2→v3 (6→8→10), 가드레일 6종, 간접 인젝션, LLM 채점기 ✅ (2026-12-02) |
| 07 LLMOps | 지표·대시보드·알림 5개, k6, 장애 훈련(알림 버그 발견·수정), Runbook 5 + 장애 보고서, 모델 교체 평가(gemma3 반려) ✅ (2026-12-02) |
| 08 통합 | 서비스 한 벌 + Docker(앱·DB·모니터링), 검색어 개선, 통합 버그 4개 수정, 설계서(DESIGN.md) ✅ (2026-12-02) |
| 09 백엔드 연동 | Spring · Node.js(TypeScript) · Python(FastAPI) step00~09 ✅ (2026-12-03) — 완성본 + 연습장, 세 앱 compose + 07 알림 재사용 |

학습 기록: [docs/til/](til/README.md) (날짜별, TIL = Today I Learned). 최근: [2026-12-03](til/2026-12-03.md)

## 남은 일 / 결정 대기

| 항목 | 상태 | 내용 |
| --- | --- | --- |
| `.env.example` 갱신 | ✅ 2026-12-01 | 금지 규칙을 `.env`, `.env.local`, `.env.*.local`, 하위 폴더 `.env` 로 좁힘 → `.env.example` 에 `AI_PROVIDER`, `LOCAL_LLM_*` 추가 |
| 셸 / 도구 설정 | 📝 직접 | `~/miniconda3/bin/conda init zsh`, Codex 에서 프로젝트 trust (→ `codex mcp list` 에 `support` 보임) |
| Claude Code MCP 승인 | 📝 직접 | 이 저장소에서 `claude` 실행 → 프로젝트 MCP `support` 승인 → `/mcp` 로 확인 |
| `langchain-mcp-adapters` | ⏸ 보류 | 아직 `mcp<2` 만 지원 → 설치하면 mcp 2.x 가 내려감. 2.x 지원되면 LangChain + MCP 비교 추가 |
| 7B 모델의 여러 단계 툴 호출 | ✅ 05 에서 확인 | 형식 오류(툴을 글자로)·지어낸 인자·미완료·되묻기 → 초안은 워크플로, 에이전트는 한도·감지·승인 필수. 업무 단위 툴(02 ex02)로 단계 줄이기 |
| RAG 최신 방식 정리 | ✅ 2026-12-02 | [04 README](../04-rag/README.md#2025년-자료와-지금2026-달라진-점) 표. 하이브리드·청크 머리말·게이트 구현, 리랭커·Agentic RAG 는 다음 |
| 내부 정보가 고객 초안에 노출 | ✅ 06 | 고객용 초안 근거 = 공개 문서만 (구조) + `internal_leak` 규칙 → v2 이후 계속 통과 |
| 한국어 키워드 검색 | 🔸 측정 완료 (2026-12-04) | 설치 없이 4가지 비교 ([04 README](../04-rag/README.md#한국어-키워드-검색-비교-2026-12-04)): 키워드 1위 simple 13/20 → `pg_trgm` 20/20. 지금 방식은 하이브리드 1위를 20 → 19 로 깎음. 조각 17개라 의미 검색이 이미 20/20 → 09 적용은 코드·번호 검색이나 문서가 많아질 때 (`pg_trgm` + GIN 인덱스부터, 그다음 형태소 분석기) |
| 리랭커 | 🔸 코드 준비 (2026-12-05) | 조사: Ollama 0.40.19 는 rerank API 없음(404) → vLLM·llama.cpp `/v1/rerank`, TEI `/rerank` 로 별도 서버. [04 리랭커](../04-rag/README.md#리랭커-2026-12-05) `reranker.py`(fallback 포함)·`06_rerank.py`. 하이브리드 hit@1 19/20, 의미 유사도 게이트는 관련 0.648 < 무관 0.691 로 겹침 → **리랭커 점수로 게이트가 갈리는지**가 핵심. 실측은 GPU 서버(vLLM) 또는 llama.cpp 반입 후 |
| Ollama 컨텍스트 4096 | 🔸 부분 확인 | 04 프롬프트는 4조각(약 1천 자)이라 안 걸림. 큰 문서·k 증가·대화 누적 시 재확인, `num_ctx` 조정 |
| 로컬 모델의 위험 답변 | ✅ 06 (Python) | `password_request` 규칙 + 평가 문항. Spring step08 로 옮길 것 |
| 02 실습 직접 풀기 | 📝 직접 | `02-tool-calling-mcp/practice/ex01~05` 를 직접 타이핑 (정답본 `practice/solutions/`) |
| 03 실습 직접 풀기 | 📝 직접 | `03-embedding-vectordb/practice/ex01~03` (정답본 `practice/solutions/`) |
| 04 실습 직접 풀기 | 📝 직접 | `04-rag/practice/ex01~03` (정답본 `practice/solutions/`) |
| 05 실습 직접 풀기 | 📝 직접 | `05-agent/practice/ex01~02` |
| 검색어 조립 개선 | ✅ 08 | 주문 관련 문의만 주문 상태를 검색어에 → 1번 문의가 "배송 지연" 섹션을 찾음 |
| 06 실습 직접 풀기 | 📝 직접 | `06-eval-guardrail/practice/ex01~03` |
| 평가셋 확대 | 📝 | 20문항+, 같은 평가 3회 반복(흔들림), 배포 전 자동 실행. 3회 반복은 [Colab 06 노트북](../colab/README.md)에 셀 준비됨 |
| Colab 노트북 00~08 | 🔸 만듦 (2026-12-06) | [colab/](../colab/README.md) 9개. **`colab` 폴더를 Google Drive 에 올리면 그 폴더가 루트** (필요한 파일 54개를 저장소와 같은 경로로 복사, `--check` 로 같은지 검사). PostgreSQL+pgvector·Ollama 는 런타임 안에 설치 → 런타임이 바뀌면 준비 셀부터 다시 (학습용이라 그대로 둠). 04·07·08 은 띄운 서버를 `show()` 로 브라우저에서 보기. 09 는 노트북 대상 아님 (세 언어 프로젝트). **Colab 실제 실행은 사용자** → 결과를 TIL 에 (GPU 이름과 함께) |
| 목표 범위 대비 빈 곳 | 📝 2026-12-06 | [다음 단계](#다음-단계-목표-범위-대비-빈-곳-2026-12-06-점검) 8개: vLLM+GPU 지표 → 공공 운영 산출물 → 폐쇄망 리허설 → GPU 장애 훈련 → 게이트웨이 → MLOps → 적재 파이프라인 → 쿠버네티스 |
| 07 실습 직접 풀기 | 📝 직접 | `07-llmops/practice/ex01~02` |
| 임베딩 서버 분리 | 📝 실전 | LLM·임베딩이 같은 Ollama → 부하 시 검색 p95 25s (평소 임베딩 0.3s), LLM 장애가 검색 장애로 번짐. 그 전까지 완화책: [임베딩 캐시](../09-backend-integration/cache-design.md) |
| NoDocRateHigh 임계값 | ✅ 2026-12-04 | "흔들림" 이 아니라 **규칙 버그**: `a / b` 라벨 짝짓기로 no_doc/no_doc = 1. `sum without (outcome)` + 10분 10건 이상 조건, `promtool test rules` 5개 ([alerts.test.yml](../07-llmops/monitoring/alerts.test.yml)) |
| 문서 작성 규칙 | ✅ 2026-12-05 | [규칙 10개](support-doc-writing.md) + 점검기 `04-rag/07_lint_docs.py` (자체 확인·사본 drift 검사). 저장된 실제 초안 105개 중 21개에 직원 지시문이 옮겨져 있었음. 표본 문서는 실측 기록·청커 테스트 때문에 **일부러 그대로** (경고 7 = 고칠 목록). 단체 주문 공백은 `no_doc` 예시라 안 채움. 남음: 고친 문서로 재평가 (GPU 서버) |
| Docker Desktop 종료 2회 | ❓ 확인 필요 | 2026-12-02 19:3x, 19:54 정상 종료 요청(POST /shutdown). 이 세션·90-extra 세션 아님 → 사용자 확인 |
| 09 Node · Python | ✅ step00~09 (2026-12-03) | Node(Express·zod·vitest, 8091) · Python(FastAPI·pytest, 8092), 각각 완성본 + 연습장. 세 언어 결과 동일 |
| Spring step04~05 | ✅ (2026-12-03) | 04 주문 사실(업무 규칙은 코드) 실측 ✅, 05 Spring 앱을 MCP 서버로(Spring AI, `protocol: STREAMABLE` 명시) → Claude Code 연결 ✅ |
| 상담원 화면 (step10) | ✅ 2026-12-04 | [frontend/](../09-backend-integration/frontend/README.md) — 세 언어 공용 화면 하나 + nginx 프록시(허용 경로·SSE·타임아웃·CSP), 연습장 SSE 파서. 브라우저 눈 확인은 사용자 몫 |
| 다음 진행 | 📝 | 사용자가 연습장 step02~10 직접 풀기, 화면을 브라우저로 열어 확인 (`http://localhost:8093`) |
| 입력 검증 오류 통일 | ✅ 2026-12-04 | step10 발견 → 세 언어 400 Problem Details + `errors[{field,message}]` (Python 422 → 400, Spring Boot 기본 JSON → ProblemDetail) |
| readiness 재검토 | ✅ 2026-12-04 | 503 은 db 만, LLM·임베딩 down 은 200 + `degraded` (세 언어). 화면 배지 "기능 저하" |
| Spring 잔여 | 🔸 부분 | ✅ 멀티 스테이지 Dockerfile 완주 (2026-12-04, 292s, 원인은 부하가 아니라 자격 증명 도우미) → 09 compose 기본으로. `POST /draft` TTFT·Gradle lock 은 **step09 실습 과제**(직접). Redis 캐시는 📘 **설계 완료** (2026-12-05) → [cache-design](../09-backend-integration/cache-design.md): 검색어 임베딩 캐시(부하 때 LLM 줄을 건너뜀) + 초안 중복 잠금만. 초안·검색 결과는 캐시 안 함 (주문 사실이 날마다 바뀜, 권한 키 실수 위험). 남음: 세 언어 구현 |
| 운영 보강 | 📝 | 문의·주문 조회 DB 장애 outcome(`order_error`) 라벨, `docker-credential-desktop` PATH 확인 (사용자 PC) |
| DB 장애 동작 | ✅ 2026-12-04 | 기동 때 DB 없음 = 세 언어 모두 종료(정상, fail fast) → compose `restart: unless-stopped`. **운영 중 DB 다운에 Node 프로세스가 죽던 버그** 고침(`pool.on('error')`). 일반 요청은 세 언어 503 + `stage: "db"`, Spring Hikari 대기 30s → 5s → [step10 후속 3](../09-backend-integration/frontend/README.md#3-db-장애--기동-때와-운영-중을-나눠-본다-컨테이너-실측) |
| 가드레일 보강 | 🔸 부분 | ✅ `prompt_leak`·`not_found_mixed` 세 언어 추가 (2026-12-04, 실제 초안 105개로 오탐 0 확인). 남음: 라틴 문자 섞임·`password_request` 오탐·미래형 약속(= 각 언어 step08 실습 과제), 문구 채점 한계 → LLM 채점기(06 `judge.py`) 붙이기 |
| 90/91/92 번외 후속 | 📝 | ~~06 VLM 평가셋 확대·반복 측정~~ ✅ 12-03 (36장×3회, 결과 재현·조용한 오류 0), 06 512px 36장 비교·지연 재측정은 **이 PC 에서 안 함** (12-04 모델 로드 실패·장당 수 분 → 전용 GPU 서버에서), `qwen2.5vl:7b` 는 Ollama 0.40.19(최신 stable)에서도 mmproj 로딩 실패 → gemma3:4b 유지, 정식 릴리스 나오면 재시도, ~~92 html 브라우저 확인~~ ✅ 12-03 → [TIL 2026-12-01](til/2026-12-01.md) |
| Ollama 업그레이드 | ✅ 판단 완료 (2026-12-02) | 0.40.19 = 최신 stable (그 위는 rc 뿐). qwen2.5vl 실패는 엔진 미지원(`unknown model architecture`) → **업그레이드 안 함**, 멀티모달은 gemma3:4b. stable 새 버전 나오면 01~03 회귀 확인 후 → [Ollama 가이드](ollama.md#버전-업그레이드-판단-운영) |
