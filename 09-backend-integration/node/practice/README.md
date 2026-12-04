# Node 연습장 — 단계별 실습 (내가 직접 입력해서 만들기)

> 완성본은 [`node/support-assistant/`](../support-assistant/) (실제로 붙여서 돌아가는 서비스).
> 여기는 **step 마다 핵심 모듈을 `TODO` 로 비워 둔 연습장**이다. 테스트가 채점기다. Spring 연습장([`spring/practice`](../../spring/practice/README.md))과 같은 문제, 같은 테스트.

## 쓰는 법

```bash
cd 09-backend-integration/node/practice
npm install
npx vitest run test/step02       # 해당 step 만 (처음엔 빨간불이 정상)
npx vitest run                   # 전부
npx vitest test/step02           # watch 모드: 저장할 때마다 다시 채점
npm run typecheck                # tsc --noEmit (타입 오류도 확인)
```

1. `src/stepNN/` 의 `TODO` 를 채운다
2. `test/stepNN/` 의 테스트를 **고치지 않고** 초록으로 만든다
3. 막히면 `solutions/stepNN/` (타입 검사·테스트 대상이 아니다 — 비교해서 보기. 통째로 `src/` 에 복사해도 통과한다)
4. 다 풀면 Claude Code 에서 `practice-reviewer` 에게 "node 연습장 step02 리뷰해줘"

- 순수 TypeScript + vitest. Express·DB·LLM 없이 돈다.
- `solutions/` 는 `tsconfig.json` 의 `include` 와 `vitest.config.ts` 의 `include` 에서 빠져 있다 (= Spring 연습장의 "컴파일 대상 아님").

## 목록

| step | 실습 | 테스트 | 완성본에서 쓰는 곳 | 상태 |
| --- | --- | --- | --- | --- |
| 02 | `SseChunkParser` — OpenAI 호환 스트리밍(SSE) 한 줄 해석 | 6개 | `src/ai/local/openAiCompatibleLlmClient.ts` 의 `stream()` | ✅ 정답 검증 (TODO 5/6 실패 → 정답 6/6) |
| 03 | `ClassificationParser` — LLM 분류 JSON 검증 (코드 블록, 한국어 값, OTHER 대체, reason 필수) | 5개 | `src/assistant/classify/classificationService.ts` | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 04 | `orderFacts` — 주문 → 사실 문장. 경과일·무료 취소·환불 기간 = **업무 규칙은 코드** (오늘 날짜를 인자로) | 5개 | `src/assistant/order/orderFacts.ts` (초안 프롬프트의 `<orders>`) | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 06 | `chunker` — 문서 → 조각. front matter, `## ` 섹션, 긴 섹션은 줄 단위 + overlap, `[문서 > 섹션]` 머리말. **04-rag/chunker.py 와 글자까지 같게** (샘플 4개 = 17조각, `test/step06/sample_docs/`) | 6개 | `src/rag/chunker.ts` (문서 등록 `POST /documents`) | ✅ 정답 검증 (TODO 6/6 실패 → 정답 6/6, 2026-12-03) |
| 07 | `rrfFuse` — 하이브리드 검색의 RRF 합치기. 점수 대신 **순위**로 `Σ 1/(60+순위)`, 두 목록 모두에 있으면 위로, 동점이면 먼저 들어온 순서, 상위 k | 6개 | `src/rag/retriever.ts` 의 `rrfFuse` (초안 근거 검색 `hybridSearch`) | ✅ 정답 검증 (TODO 6/6 실패 → 정답 6/6, 2026-12-03) |
| 08 | `checkOutput` — 출력 가드레일 6규칙 (비밀번호 요구, 한 일 보고, 외국 문자, 내부 금액, **근거에 없는 연락처**, **자리표시자**) + `findContacts`. 06 정규식은 주어지고, 새 2규칙의 정규식은 직접 | 8개 | `src/assistant/guard/guardrails.ts` (초안 응답의 `violations`·`needsReview`) | ✅ 정답 검증 (TODO 8/8 실패 → 정답 8/8, 2026-12-03) (완성본은 step10 후속에서 `prompt_leak`·`not_found_mixed` 를 더해 8규칙 — 연습장은 6규칙 그대로) |
| 09 | `outcomeOf` + `ALL_OUTCOMES` — 초안 결과·예외 → 지표 라벨 (`ok`·`no_doc`·`needs_review`·`search_error`·`llm_error`, **404·400 은 세지 않음**). 라벨 0 초기화용 목록 | 7개 | `src/ops/metrics.ts` (`llm_requests_total{outcome}`, `GET /metrics`) | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7, 2026-12-03) |

## Java 와 다르게 쓰는 것 (이 연습에서 만나는 TS 문법)

| Java (Spring 연습장) | TypeScript (여기) |
| --- | --- |
| `Optional<Chunk>` / `Optional.empty()` | `Chunk \| null` / `return null` |
| `enum Category { REFUND, ... }` | `const CATEGORIES = ['REFUND', ...] as const` + `type Category = (typeof CATEGORIES)[number]` |
| Jackson `root.path("choices").path(0)` | 옵셔널 체이닝 `root.choices?.[0]` |
| `node.isString()` | `typeof x === 'string'` |
| `catch (JacksonException e)` | `try { JSON.parse(...) } catch { ... }` (`JSON.parse` 는 `SyntaxError`) |
| `assertThatThrownBy(...).isInstanceOf(X.class)` | `expect(() => ...).toThrow(X)` |
| `LocalDate` / `ChronoUnit.DAYS.between` | `'YYYY-MM-DD'` 문자열 + `daysBetween` (UTC 자정으로 읽어 빼기). `Date` 는 시각이라 시간대가 끼어든다 |
| `switch` 식 + `yield` | `switch` 문 + `return`. `case` 를 다 쓰면 TS 가 "끝에 return 없음" 을 따지지 않는다 (완전성 검사) |
| `deliveredAt` null → 실행 중 NPE | `string \| null` → `null` 확인 없이 쓰면 **컴파일 오류** |
| `text.lines()` / Python `splitlines()` | `text.split(/\r\n\|\r\|\n/)` + 끝 빈 문자열 제거 (`'a\n'.split('\n')` = `['a', '']`) |
| Python `current[-overlap:]` / Java `substring(len - overlap)` | `current.slice(-overlap)` (음수 = 뒤에서부터. 길이보다 크면 전체) |
| `LinkedHashMap` (넣은 순서 유지) / Python `dict` | `Map` (넣은 순서 유지) |
| `list.sort(comparator)` (안정 정렬) / Python `sorted(key=..., reverse=True)` | `arr.sort((a, b) => b.score - a.score)` (ES2019 부터 안정 정렬 보장). 원본을 바꾸므로 `[...map.values()]` 처럼 새 배열에 |
| `Pattern.DOTALL` / Python `re.S` | `[\s\S]` (JS 정규식 `.` 은 줄바꿈을 못 넘는다. 또는 `/s` 플래그) |
| `Pattern.compile(...)` + `matcher.find()` / Python `re.search` | 정규식 리터럴 `/.../` + `re.exec(text)` (없으면 `null`) |
| Python `re.findall` / Java `while (m.find())` | `g` 플래그 + `text.match(re)` (전부, 없으면 `null`). `g` 정규식에 `.test()`·`.exec()` 를 반복하면 `lastIndex` 때문에 결과가 바뀐다 |
