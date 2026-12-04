# Python 연습장 — 단계별 실습 (내가 직접 입력해서 만들기)

> 완성본은 [`python/support-assistant/`](../support-assistant/) (실제로 돌아가는 FastAPI 서비스).
> 여기는 **step 마다 핵심 모듈을 `TODO` 로 비워 둔 연습장**이다. 테스트가 채점기다. [Spring 연습장](../../spring/practice/README.md) 과 같은 문제.

## 쓰는 법

```bash
conda activate ai-basic
cd 09-backend-integration/python/practice
python -m pytest tests/test_step02_sse_chunk_parser.py     # 해당 step 만 (처음엔 빨간불이 정상)
python -m pytest                                           # 전부
```

1. `stepNN/` 의 `TODO` 를 채운다
2. `tests/test_stepNN_*.py` 를 **고치지 않고** 초록으로 만든다
3. 막히면 `solutions/stepNN/` (pytest 수집 대상이 아니다 — `pytest.ini` 의 `norecursedirs`)
4. 다 풀면 Claude Code 에서 `practice-reviewer` 에게 "python 연습장 step02 리뷰해줘"

- 순수 Python 3.12 + pytest. FastAPI·DB·LLM 없이 돈다.
- 채점기가 맞는지 정답으로 돌려 보기: `PRACTICE_SOLUTIONS=1 python -m pytest` (`conftest.py` 가 `solutions/` 를 먼저 import)

## 목록

| step | 실습 | 테스트 | 완성본에서 쓰는 곳 | 상태 |
| --- | --- | --- | --- | --- |
| 02 | `SseChunkParser` — OpenAI 호환 스트리밍(SSE) 한 줄 해석 | 6개 | `app/ai/openai_compatible.py` 의 `stream()` | ✅ 정답 검증 (TODO 6/6 실패 → 정답 6/6) |
| 03 | `classification_parser` — LLM 분류 JSON 검증 (코드 블록, 한국어 값, OTHER 대체, reason 필수) | 5개 | `app/assistant/classify/service.py` | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 04 | `order_facts.fact` — 주문 → 사실 문장. 경과일·무료 취소·환불 기간 (**업무 규칙은 코드로**) | 5개 | `app/assistant/order/facts.py` | ✅ 정답 검증 (TODO 5/5 실패 → 정답 5/5) |
| 06 | `chunker` — Markdown 문서 → 조각. front matter, `## ` 섹션, 300자 넘으면 줄 단위 + 끝 50글자 겹치기, `[제목 > 섹션]` 머리말 (원본 `04-rag/chunker.py` 와 글자까지 같게, 샘플 4개 = 17조각) | 7개 | `app/rag/chunker.py` | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7) |
| 07 | `rrf_merge` — 벡터·키워드 검색 결과를 **순위로** 합치기 (RRF: `Σ 1/(60+순위)`, 같은 조각은 합산, 상위 k, 동점은 먼저 들어온 순서) | 7개 | `app/rag/retriever.py` 의 `rrf_merge` | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7) |
| 08 | `check_output` — 출력 가드레일 6규칙 (password_request·claimed_action·foreign_script·internal_leak + **invented_contact**·**placeholder**). 정규식은 주어지고 "규칙을 조립하는 코드"를 쓴다: 결과 순서, 정렬, 중복 제거, 허용 연락처·마스킹 태그 제외 | 9개 | `app/assistant/guardrails.py` 의 `check_output` | ✅ 정답 검증 (TODO 9/9 실패 → 정답 9/9) (완성본은 step10 후속에서 `prompt_leak`·`not_found_mixed` 를 더해 8규칙 — 연습장은 6규칙 그대로) |
| 09 | `outcome_of` + `ALL_OUTCOMES` — 초안 결과(또는 예외) → `llm_requests_total{outcome}` 라벨. 검색 실패·LLM 실패 3종·no_doc(needs_review 보다 먼저)·needs_review·ok, **404·400·처음 보는 예외는 세지 않음**, 라벨 0 초기화 목록 | 7개 | `app/ops/metrics.py` 의 `outcome_of`, `ALL_OUTCOMES` | ✅ 정답 검증 (TODO 7/7 실패 → 정답 7/7) |

> Spring 연습장 step02 는 TODO 상태에서 6개 중 5개가 실패한다 ("무시할 줄" 테스트는 빈 구현도 통과). Python 판은 그 테스트에 "data 줄은 None 이 아니어야" 를 한 줄 더 넣어서 TODO 상태에서 6개 모두 실패한다.

## Java 와 다르게 생각할 점

| Java | Python |
| --- | --- |
| `Optional.empty()` | `None` |
| `JsonNode.path("a").path(0)` (없으면 MissingNode) | `dict.get("a")`, `(x or [])` — 없으면 `None`, 인덱스는 비었는지 먼저 확인 |
| `node.isString()` | `isinstance(v, str)` |
| `JacksonException` | `json.JSONDecodeError` |
| `switch` 식 | `match` 문 (`case "HIGH" \| "높음":`) |
| `Enum.valueOf(name)` (없으면 IllegalArgumentException) | `Category("REFUND")` (없으면 ValueError) |
| `ChronoUnit.DAYS.between(a, b)` | `(b - a).days` (`date` 끼리 빼면 `timedelta`) |
| `switch` 식 (enum 빠지면 컴파일 에러) | `match` (빠져도 조용히 지나감 → 끝에 `raise`) |
| `record Order(...)` | `@dataclass(frozen=True) class Order` |
