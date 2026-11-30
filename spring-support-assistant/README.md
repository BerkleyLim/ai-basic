# spring-support-assistant

**기존 Spring Boot 서비스에 AI 기능을 단계별로 붙여보는 연습 프로젝트.**

"고객 문의 관리" 라는 평범한 백엔드 서비스(step00)에서 시작해서,
LLM → 스트리밍 → 구조화 출력 → Tool Calling → MCP → RAG → 평가 → 운영 순서로 하나씩 붙인다.

설계 기반: [고객지원 앱에 AI 문서 검색 붙이기](../docs/notes/rag-support-assistant.md)

## 실습 시나리오 (노트 인용)

이 프로젝트의 모든 step 은 손으로 정리한 고객지원 노트의 시나리오를 그대로 따른다.

> 상담원이 문의 화면에서 **"답변 초안 만들기"** 를 누르면, 백엔드가 문의 내용과 관련 FAQ 를 가져와
> **"초안과 참고 문서"** 를 돌려주는 기능으로 붙이는 게 좋음
> — [노트: 멀티 스키마 구성](../docs/notes/rag-support-assistant.md#멀티-스키마-구성)

> 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
> — [노트: 결론](../docs/notes/rag-support-assistant.md#결론)

step01 에서는 "문서 검색" 없이 LLM 호출만 하고, step06~07 에서 노트의 완성형(문서 검색 + 출처)에 도달한다.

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

| Step | 붙이는 기능 | 핵심 개념 | 노트 근거 | 상태 |
| --- | --- | --- | --- | --- |
| [00](steps/step00-base-service.md) | 기존 서비스: 문의 CRUD | Spring Boot + JPA + PostgreSQL (AI 없음) | `support.ticket`, 멀티 스키마 | ✅ |
| [01](steps/step01-llm-draft.md) | 상담원 "답변 초안 만들기" | LLM API 호출, 트랜잭션 분리, 에러 처리 | "답변 초안 만들기" 버튼 | ✅ |
| 02 | 초안 스트리밍 | SSE (`SseEmitter`), 비동기 | 상담원 화면 UX | 📝 |
| 03 | 문의 자동 분류 (카테고리, 긴급도) | 구조화 출력 → DB 저장 | (보충) | 📝 |
| 04 | 주문 조회 툴로 정확한 초안 | Tool Calling 루프 | "문의 조회"를 툴로 | 📝 |
| 05 | 이 앱의 기능을 MCP 서버로 노출 | MCP (Claude Code / Desktop 에서 문의 조회) | "문의 조회 / 문서 검색"을 툴로 | 📝 |
| 06 | FAQ 문서 등록 | 청킹, 임베딩, pgvector (`rag` 스키마) | "문서 등록은 별도", `rag.chunks` | 📝 |
| 07 | 문서 검색 기반 초안 + 출처 | RAG, 권한 필터, 출처는 백엔드가 | 결론 · 아키텍처 1~3번 | 📝 |
| 08 | 초안 품질 평가, 인젝션 방어 | 평가셋, 가드레일 | "자동 발송이 아니라 초안", 프롬프트 예시 | 📝 |
| 09 | 운영 | 토큰/비용 로그, Redis 캐시, Docker | 연결 풀 하나 · 캐시 ([DB 노트](../docs/notes/ai-project-db.md)) | 📝 |

## 실행

```bash
# 1. 저장소 루트에서 DB 실행
docker compose up -d --wait

# 2. API 키 (저장소 루트의 .env 를 자동으로 읽음)
#    ANTHROPIC_API_KEY=sk-ant-...

# 3. 앱 실행 (이 폴더에서)
cd spring-support-assistant
./gradlew bootRun
```

- 앱: http://localhost:8090
- DB: `localhost:5433` (user/pw `ai`/`ai`, DB `ai_basic`) — 로컬 PostgreSQL(5432) 과 충돌 피하려고 5433
- IntelliJ 로 열 때는 `spring-support-assistant` 폴더를 프로젝트로 열고, JDK 21 선택

## 구조

```
src/main/java/com/example/assistant/
├── ticket/       기존 서비스 (step00) — AI 와 무관, 건드리지 않음
├── ai/           LLM 클라이언트 설정 (step01~)
├── assistant/    AI 기능 (step01~) — 기존 서비스 "옆에" 붙인다
└── common/       예외 처리
```

> 핵심 원칙: **기존 코드(`ticket/`)는 최대한 건드리지 않고**, AI 기능은 `assistant/` 에 추가한다.
> 실무에서도 AI 를 붙일 때 기존 도메인을 흔들지 않는 게 안전하다.

## 기술 스택

Java 21 · Spring Boot 4.2 · Spring Data JPA · PostgreSQL 17 + pgvector · Anthropic Java SDK 3.14
