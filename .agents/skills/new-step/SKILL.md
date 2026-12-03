---
name: new-step
description: 09-backend-integration/spring/support-assistant (Spring 완성본) 에 새 step(예 step02 SSE, step05 MCP 서버)을 추가할 때 쓰는 절차. 코드 추가, step 문서 작성, README 표 갱신까지.
---

# Spring step 추가 절차

1. **선행 확인**: `09-backend-integration/spring/support-assistant/README.md` 의 Steps 표에서 이번 step 의 기능, 노트 근거, 짝이 되는 Python 단계를 확인한다. 직전 step 문서의 "다음" 섹션도 읽는다.
2. **코드**
   - 기존 `ticket/` 은 수정하지 않는다. AI 기능은 `assistant/`, `ai/`, `rag/`, `mcp/` 등 새 패키지에.
   - LLM 은 `LlmClient` 를 통해 호출 (자체 LLM 기본). `@Transactional` 밖에서 호출.
   - 새 예외는 `common/GlobalExceptionHandler` 에 매핑.
3. **검증**: `docker compose up -d --wait` → `./gradlew compileJava` → `./gradlew bootRun` → curl 로 정상/에러 케이스 확인. 못 한 검증은 문서와 보고에 그대로 적는다.
4. **문서** `09-backend-integration/spring/support-assistant/steps/stepNN-<이름>.md`, 형식:
   목표(선행 Python 단계 링크) → 📌 노트 인용 (`docs/notes/rag-support-assistant.md`) → 설계도 (전체 중 위치 mermaid: 완료 초록/예정 회색, 클래스 구조도) → 흐름 (sequenceDiagram) → 추가한 파일 (Python 대응 열) → 핵심 포인트 → 실행 & 확인 (curl) → 실습 과제 (체크박스) → 다음.
5. **갱신**: Spring README Steps 표 상태 ✅ + 링크, 프론트 트랙 표, 루트 README 표, `docs/roadmap.md` 진행 현황, 직전 step 문서의 "다음" 링크.
6. 커밋은 사용자가 요청할 때: `feat: stepNN <한글 요약>`, 푸터 없음.
