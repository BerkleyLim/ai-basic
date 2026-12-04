# Spring 연습장 — 단계별 실습 (내가 직접 입력해서 만들기)

> 완성본은 [`spring/support-assistant/`](../support-assistant/README.md) (실제로 붙여서 돌아가는 서비스).
> 여기는 **step 마다 핵심 클래스를 `TODO` 로 비워 둔 연습장**이다. 테스트가 채점기다.

## 쓰는 법

```bash
cd 09-backend-integration/spring/practice
./gradlew test --tests "*step02*"     # 해당 step 만 (처음엔 빨간불이 정상)
./gradlew test                         # 전부
```

1. `src/main/java/practice/stepNN/` 의 `TODO` 를 채운다
2. `src/test/java/practice/stepNN/` 의 테스트를 **고치지 않고** 초록으로 만든다
3. 막히면 `solutions/stepNN/` (컴파일 대상이 아니다 — 비교해서 보기)
4. 다 풀면 Claude Code 에서 `practice-reviewer` 에게 "spring 연습장 step02 리뷰해줘"

- 순수 Java 21 + JUnit 5 + AssertJ (+ Jackson 3). Spring 컨테이너를 띄우지 않아서 빠르다. LLM·DB 없이 돈다.
- 완성본과 같은 버전(Jackson 3 = `tools.jackson.*`)을 쓴다.

## 목록

| step | 실습 | 테스트 | 완성본에서 쓰는 곳 | 상태 |
| --- | --- | --- | --- | --- |
| 02 | `SseChunkParser` — OpenAI 호환 스트리밍(SSE) 한 줄 해석 | 6개 | `ai/local/OpenAiCompatibleLlmClient#stream` | ✅ 정답 검증 (TODO 상태 5/6 실패 → 정답 6/6) |
| 03 | `ClassificationParser` — LLM 분류 JSON 검증 (코드 블록, 한국어 값, OTHER 대체, reason 필수) | 5개 | `assistant/classify/ClassificationService` | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 04 | `OrderFacts` — 업무 규칙(경과일, 무료 취소, 환불 기간)을 코드로 | 5개 | `assistant/order/OrderFacts` | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 06 | `MarkdownChunker` — 문서 → 조각 (front matter, `## ` 섹션, 줄 단위 + overlap, 머리말). 04-rag/chunker.py 와 글자까지 같게 | 6개 | `rag/chunk/MarkdownChunker` | ✅ 정답 검증 (TODO 6/6 실패 → 정답 6/6) |
| 07 | `RrfFusion` — 하이브리드 검색의 RRF 합치기 (점수 대신 순위로, 같은 조각 합치기, 동점은 먼저 들어온 순서, 상위 k) | 6개 | `rag/search/RrfFusion` (`DocumentRetriever#hybridSearch`) | ✅ 정답 검증 (TODO 6/6 실패 → 정답 6/6) |
| 08 | `OutputGuardrails` — 출력 가드레일 6규칙 (비밀번호 요구, 하지 않은 일, 외국 문자, 내부 금액, 지어낸 연락처, 자리표시자) + 오탐 사례 | 7개 | `assistant/guardrail/OutputGuardrails` (`AssistantService` → `needsReview`) | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7) (완성본은 step10 후속에서 `prompt_leak`·`not_found_mixed` 를 더해 8규칙 — 연습장은 6규칙 그대로) |
| 09 | `DraftOutcomes` — 초안 결과/예외 → 지표 라벨 `llm_requests_total{outcome}` + `ALL_OUTCOMES`(기동 시 0 초기화 목록) + 0 줄. 404·400 은 세지 않음 | 7개 | `ops/DraftOutcomes` (`DraftMonitor` → `AssistantMetrics`) | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7) |
