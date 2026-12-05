# ai-basic

AI 백엔드 엔지니어 기본기 학습 저장소.
기존 백엔드(Java/Spring, Node.js) 시스템에 **LLM, RAG, MCP, Agent** 를 붙이고 **운영**하는 데 필요한 것을 제로 베이스부터 실습한다.

> **기본 전제는 자체 LLM** (Ollama / vLLM). 공공기관처럼 외부 LLM API(GPT/Claude/Gemini)를 못 쓰는 환경을 기준으로 한다.
> Java(Spring)로 만들든 Python 으로 만들든, **AI 는 사내 서버의 모델로 돌아가야 한다.** Claude API 는 품질 비교용 선택지로만 둔다. → [자체 LLM](docs/self-hosted-llm.md)

## 시작하기

1. [실행 방법 모음](docs/run.md) — 다 잊었을 때 이것만 보고 켜고 끄기
2. [환경 설정](docs/setup.md) — **내 PC 설치 현황**, Miniconda, Ollama(자체 LLM) 설치
3. [학습 방법](docs/how-to-study.md) — 예제 → 실습 → 기록 루틴
4. [전체 로드맵](docs/roadmap.md)
5. [AI 코딩 도구 설정](docs/ai-coding-tools.md) — CLAUDE.md / AGENTS.md / 역할 에이전트 / Skills / MCP 가 무엇인지 (먼저 익히기)
6. [Colab 노트북 00~08](colab/README.md) — 같은 단계를 **Colab GPU** 에서. 노트북 하나만 올려도 돈다 (코드·DB·LLM 이 다 노트북 안에서). 평가 반복·부하·리랭커처럼 PC 에서 오래 걸리는 측정용

## 단계

| 단계 | 내용 | 상태 |
| --- | --- | --- |
| [00-concepts](00-concepts/README.md) | **전체 개념도**, 자체 LLM(모델 서빙), 토큰, 임베딩, RAG, Tool Calling, MCP, Agent | 📘 문서 |
| [01-llm-api](01-llm-api/README.md) | LLM API 호출, 스트리밍, 구조화 출력, 멀티턴, FastAPI | ✅ 예제 + 실습 |
| [02-tool-calling-mcp](02-tool-calling-mcp/README.md) | Tool Calling 루프(자체 LLM), **고객지원 MCP 서버**(stdio / HTTP) + Claude Code · Codex 연결, 우리 앱 + MCP, LangChain 비교 | ✅ 예제 |
| [03-embedding-vectordb](03-embedding-vectordb/README.md) | 자체 임베딩(bge-m3), 코사인 유사도, pgvector 검색 + 권한 필터, 검색 평가 | ✅ 예제 + 실습 |
| [04-rag](04-rag/README.md) | 청킹 → 등록 → 하이브리드 검색(권한 필터) → 자체 LLM 답변 + **출처는 백엔드가**, `/assistant/ask` API, 2025년 이후 달라진 RAG | ✅ 예제 + 실습 |
| [05-agent](05-agent/README.md) | 워크플로 vs 에이전트 실측(7B 에이전트의 실패 유형), Agentic RAG, 한도·형식 오류 감지, **업무 규칙은 코드 + 사람 승인** | ✅ 예제 + 실습 |
| [06-eval-guardrail](06-eval-guardrail/README.md) | 실제 사고로 만든 평가셋 10문항, 프롬프트 v1→v2→v3 회귀 테스트(6→8→10), 입력·출력 가드레일, 간접 인젝션, LLM 채점기 | ✅ 예제 + 실습 |
| [07-llmops](07-llmops/README.md) | **AI 인프라 운영**: 지표(TTFT·p95·토큰), Prometheus·Grafana·알림, k6 부하, 장애 훈련(알림 미발생 버그 발견), Runbook 5개 + 장애 보고서, 모델 교체 평가 | ✅ 예제 + 실습 |
| [08-integration](08-integration/README.md) | **통합**: 01~07 을 서비스 한 벌로 (MCP·검색·자체 LLM·가드레일·지표), `docker compose up` 한 번, Java·Node 이식 설계서 | ✅ 서비스 + Docker |
| [09-backend-integration](09-backend-integration/README.md) | **백엔드 연동**: 08 설계를 언어별로 — Spring · Node.js(TypeScript) · Python(FastAPI), 각각 완성본 + 연습장(테스트 채점). 세 언어 step00~09 ✅ (완성본 + 연습장) + step10 상담원 화면(세 언어 공용, nginx 프록시) ✅ | ✅ |
| [90-extra](90-extra/README.md) | 번외 기본기 7장: 데이터, ML 기초·지표, numpy 신경망·어텐션, LLM 메모리·양자화·LoRA, 이상 탐지, 자체 VLM 멀티모달, ML vs LLM 종합 실습 | ✅ 번외 |
| [91-foundations](91-foundations/README.md) | 기초·참조 노트북 6장: 파이썬(Java·Node 비교), 수학, 고전 ML, 시계열, CNN·RNN, 생성·강화학습 | ✅ 참조 |
| [92-python-in-browser](92-python-in-browser/README.md) | 브라우저에서 Python (Pyodide/WebAssembly) | ✅ 참조 |

## 실습 프로젝트: Spring Boot 에 AI 붙이기

[09 · Spring 완성본](09-backend-integration/spring/support-assistant/README.md) — 평범한 "고객 문의" 서비스에 LLM → MCP → RAG → 운영까지 **step 단위로** 붙여보는 연습 프로젝트.
Python 단계에서 원리를 익히고, 같은 기능을 Spring 에 적용한다.

| Step | 기능 | 상태 |
| --- | --- | --- |
| 00 | 기존 서비스 (문의 CRUD) | ✅ |
| 01 | LLM 답변 초안 | ✅ |
| 01b | LLM 교체 구조: **자체 LLM(Ollama) 기본**, Claude 비교용 | ✅ |
| 02 | 초안 스트리밍 (SSE, 가상 스레드, TTFT) | ✅ |
| 03 | 문의 자동 분류 (JSON 스키마 구조화 출력 → 검증 → 저장) | ✅ |
| 04 | 주문 조회를 붙인 정확한 초안 (워크플로, **업무 규칙은 코드**) | ✅ |
| 05 | 이 앱을 MCP 서버로 (Claude Code 연결) | ✅ |
| 06 | 문서 등록 (청킹, 임베딩 bge-m3, pgvector) | ✅ |
| 07 | 문서 검색 기반 초안 + 출처 (하이브리드 검색, 권한 필터는 SQL, 출처는 백엔드가) | ✅ |
| 08 | 평가·가드레일 (입력 마스킹·인젝션 표시, 출력 규칙 6개 → 검토 표시, 관련성 문턱, 평가셋 12문항을 API 로) | ✅ |
| 09 | 운영 (지표·헬스체크 live/ready·구조화 로그·Docker, 세 앱 + Prometheus + Grafana compose) | ✅ |
| 10 | 상담원 화면 (세 언어 공용, [frontend/](09-backend-integration/frontend/README.md)) — nginx 프록시·SSE 버퍼링·XSS·검토 표시 | ✅ |

연습: [09 · Spring 연습장](09-backend-integration/spring/practice/README.md) — step 마다 핵심 클래스를 `TODO` 로 비우고 **JUnit 테스트가 채점** (`./gradlew test --tests "*step02*"`)

## 문서

- 📒 [학습 기록 (TIL)](docs/til/README.md) — 날짜별로 한 것, 실측, 에러 해결. **여기만 보면 지난 작업이 다 나온다**
- 📌 [남은 일 / 결정 대기](docs/roadmap.md#남은-일--결정-대기)
- [자체 LLM (온프레미스) 고려하기](docs/self-hosted-llm.md) — Ollama / vLLM, 로컬 임베딩, 공공기관 환경
- [Ollama 가이드](docs/ollama.md) — 설치, 명령어, API, 동작 원리, 설정, 폐쇄망 반입, 장애 대응
- [Python 패키지 관리](docs/python-packages.md) — requirements.txt · environment.yml · lock, **폐쇄망 반입 절차**
- [LangChain 은 무엇인가](docs/langchain.md) — LLM · Ollama · LangChain 층 구분, 직접 구현과 비교, 운영 주의점
- [기존 Java / Node.js 프로젝트에 AI 붙이기](docs/integration-java-node.md)
- [프론트엔드에서 AI 기능 연동하기](docs/integration-frontend.md)
- [RAG 에 넣을 고객지원 문서 작성 규칙](docs/support-doc-writing.md) — 직원 지시문을 고객 문서에 섞지 않기, 점검기 `04-rag/07_lint_docs.py`
- 설계 노트
  - [AI 프로젝트에서 쓰는 DB 정리](docs/notes/ai-project-db.md)
  - [예시: 고객지원 앱에 AI 문서 검색 붙이기](docs/notes/rag-support-assistant.md)

## 빠른 실행

> 켜기·확인·끄기 전체 명령: **[실행 방법 모음](docs/run.md)**

```bash
conda env create -f environment.yml   # 처음 한 번
conda activate ai-basic
cp .env.example .env                  # 필요한 키 입력
python 01-llm-api/01_basic.py

docker compose up -d --wait     # PostgreSQL(pgvector, :5433) + Redis
```

## 기술 스택

Python 3.12 · Miniconda · FastAPI · Java 21 · Spring Boot 4 · Anthropic SDK (Python / Java) · Ollama / vLLM (자체 LLM) · PostgreSQL + pgvector · Redis · Docker
