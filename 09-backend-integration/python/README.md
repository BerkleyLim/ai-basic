# 09 · Python (FastAPI)

> 설계: [08 DESIGN.md](../../08-integration/DESIGN.md) · step 번호: [09 README](../README.md#step-번호-세-언어-공통) · 같은 step 의 Spring 판: [spring/support-assistant](../spring/support-assistant/README.md)

- 01~08 은 **주제별** 예제였다. 여기는 Spring·Node 와 같은 **문의 서비스 한 벌을 step 별로** 키운다 (언어별 비교용).
- `support-assistant/` (완성본, FastAPI) + `practice/` (TODO + pytest 채점) — Spring 과 같은 step 번호, 같은 API, 같은 응답 JSON.
- 공통 설명(왜 초안인가, 왜 트랜잭션 밖인가 등)은 Spring step 문서에 있다. 여기 step 문서는 **Python/FastAPI 에서 달라지는 점**만.

## 진행 상황

| step | 기능 | 문서 | 연습장 | 상태 |
| --- | --- | --- | --- | --- |
| 00 | 기존 서비스: 문의 CRUD (AI 없음) | [step00](support-assistant/steps/step00-base-service.md) | | ✅ |
| 01 | LLM 답변 초안 + LLM 교체 구조 (자체 LLM 기본) | [step01](support-assistant/steps/step01-llm-draft.md) | | ✅ |
| 02 | 초안 스트리밍 (SSE, TTFT) | [step02](support-assistant/steps/step02-sse-streaming.md) | [step02](practice/README.md) SSE 한 줄 해석기 (6개) | ✅ |
| 03 | 문의 자동 분류 (JSON 스키마 → 검증 → 옆 테이블) | [step03](support-assistant/steps/step03-classification.md) | [step03](practice/README.md) 분류 JSON 검증기 (5개) | ✅ |
| 04 | 주문 조회를 붙인 정확한 초안 (워크플로, **업무 규칙은 코드**) | [step04](support-assistant/steps/step04-order-facts.md) | [step04](practice/README.md) 주문 사실 업무 규칙 (5개) | ✅ |
| 05 | 이 앱의 조회 기능을 MCP 서버로 (같은 앱·포트, Streamable HTTP `/mcp`) | [step05](support-assistant/steps/step05-mcp-server.md) | | ✅ |
| 06 | FAQ·규정 문서 등록 (청킹 → 임베딩 **트랜잭션 밖** → pgvector, 재등록 = 교체) | [step06](support-assistant/steps/step06-document-ingest.md) | [step06](practice/README.md) 청커 (7개) | ✅ |
| 07 | 문서 검색 기반 초안 + 출처 (하이브리드 검색 RRF, **권한 필터는 SQL**, **출처는 백엔드**, 0건이면 LLM 안 부름) | [step07](support-assistant/steps/step07-rag-draft.md) | [step07](practice/README.md) RRF 합치기 (7개) | ✅ |
| 08 | 평가·가드레일 (입력 마스킹·인젝션 표시, **관련성 문턱**, 출력 6규칙 → `needsReview`, 평가셋 12문항 HTTP 실행기 `python -m eval.run_eval`) | [step08](support-assistant/steps/step08-eval-guardrail.md) | [step08](practice/README.md) 출력 가드레일 (9개) | ✅ |
| 09 | 운영 (Prometheus 지표 `/metrics` — 이름·라벨·버킷 08 과 같게, **라벨 0 초기화**, 헬스체크 **live ≠ ready** (LLM·임베딩·DB 실제 확인), 초안마다 JSON 로그 한 줄, Dockerfile 멀티 스테이지·non-root) | [step09](support-assistant/steps/step09-ops.md) | [step09](practice/README.md) 결과 → 지표 라벨 (7개) | ✅ |

## 실행

```bash
docker compose up -d --wait                  # 저장소 루트: PostgreSQL :5433
brew services start ollama                   # 자체 LLM (qwen2.5:7b) + 임베딩 (bge-m3, step06~)
conda activate ai-basic                      # venv 아님 (fastapi, uvicorn, psycopg, httpx, pytest, mcp 포함)

cd 09-backend-integration/python/support-assistant
uvicorn app.main:app --port 8092             # Spring 8090, Node 8091, Python 8092
# → http://localhost:8092/docs  (Swagger UI 기본 제공)
# → http://localhost:8092/mcp   (step05: MCP Streamable HTTP, 같은 포트)

python -m pytest                             # 단위 테스트 (DB·LLM 없이)
python -m eval.run_eval                      # step08 평가셋 (앱이 떠 있어야 함, LLM 사용 — 기본 pytest 에는 안 들어감)
curl localhost:8092/health/ready             # step09: LLM·임베딩·DB 확인 (하나라도 down 이면 503). /health/live 는 의존성 안 봄
curl localhost:8092/metrics                  # step09: Prometheus 지표

docker build -t support-assistant-py:step09 .          # step09: 이 폴더가 빌드 컨텍스트 (앱 전용 requirements.txt)
docker run --rm -p 8092:8092 support-assistant-py:step09   # DB·Ollama 는 호스트 것 (host.docker.internal)
cd ../practice && python -m pytest           # 연습장 채점 (처음엔 빨간불이 정상)
```

- DB: Spring 과 같은 `ai_basic` DB, 스키마만 **`support_py`** (Spring `support` 와 섞이지 않게). 앱 시작 때 테이블 생성 + 샘플 문의 3건 + 샘플 주문 3건 (step04).
- 환경변수 (기본값은 Spring 과 같음): `LOCAL_LLM_BASE_URL`(http://localhost:11434/v1), `LOCAL_LLM_MODEL`(qwen2.5:7b), `LOCAL_LLM_TIMEOUT`(120초), `LOCAL_LLM_MAX_TOKENS`(2048), `LOCAL_LLM_API_KEY`(vLLM `--api-key` 일 때만), `DATABASE_URL`.
- step08: `RELEVANCE_MIN_SIMILARITY`(0.55 — 고객용 검색의 벡터 유사도 최고값이 이보다 낮으면 LLM 을 안 부름), `ASSISTANT_LOG_LEVEL`(INFO. `DEBUG` 면 LLM 에 보낸 프롬프트를 로그로 — 마스킹 확인용).
- step07 권한: 요청 헤더 `X-User-Role: agent|admin` (없으면 agent). **인증이 없는 연습용 자리표시자** — 운영은 인증 토큰의 권한으로.
- step06 임베딩: `EMBEDDING_BASE_URL`(http://localhost:11434/v1), `EMBEDDING_MODEL`(bge-m3), `EMBEDDING_DIMS`(1024 — 테이블 `vector(1024)` 와 같아야 함), `EMBEDDING_TIMEOUT`(120초). 샘플 문서는 기동 때 자동 등록하지 않는다 → `POST /documents/sample`.
- `.env` 는 읽지 않는다 (자체 LLM 은 키가 필요 없다).
- step09: `requirements.txt` (이 폴더) 는 **Docker 이미지 전용** — 루트 `requirements.lock.txt` 에서 이 앱이 쓰는 36개만 뽑은 것 (`python -m scripts.gen_requirements > requirements.txt`). 개발 환경은 그대로 conda + 루트 파일.

## 구조

```
support-assistant/
├── app/
│   ├── main.py             앱 조립: 라우터 등록, 예외 핸들러, lifespan(테이블 생성·샘플)
│   ├── dependencies.py     Depends 용 객체 조립 (= @Configuration/@Bean)
│   ├── common/             config(환경변수), db(연결), errors(예외 → ProblemDetail)
│   ├── ticket/             기존 서비스 (step00) — AI 를 모른다
│   ├── order/              기존 주문 시스템 흉내 (step04, 조회 전용)
│   ├── ai/                 LlmClient, OpenAiCompatibleLlmClient(httpx), SseChunkParser, EmbeddingClient (06)
│   ├── assistant/          AI 기능 (step01~): 초안, 스트리밍, classify/ (03), order/facts (04), mcp/tools (05), prompts (07),
│   │                       guardrails (08: mask_pii·detect_injection·check_output, 순수 함수)
│   ├── ops/                step09: metrics (SupportMetrics·outcome_of·요청별 JSON 로그), health (live/ready), router (/metrics, /health*)
│   └── rag/                step06~: chunker(순수 함수), 문서·조각 테이블(pgvector), DocumentService, /documents
│                           step07: retriever (vector·keyword·RRF, 권한 필터 SQL), /documents/search
├── docs/                   샘플 규정 문서 4개 (04-rag/sample_docs 복사본, front matter 포함)
├── eval/                   step08: 평가셋 eval_set.jsonl (12문항) + 실행기 run_eval.py (HTTP 블랙박스), reports/ (커밋 안 함)
├── scripts/                확인용 스크립트 (step06: 질문 → top3 거리, step09: gen_requirements — 이미지용 requirements.txt)
├── Dockerfile, .dockerignore, requirements.txt   step09 (이미지 전용)
├── tests/                  pytest (파서, LLM 클라이언트 MockTransport, API 계층 가짜 주입)
└── steps/                  step 문서
practice/
├── step02/ ~ step09/       TODO 파일 (05 는 연습장 없음)
├── tests/                  채점기 (고치지 않는다)
└── solutions/              정답 (pytest 수집 대상 아님)
```

## Spring ↔ Python 대응표

| Spring (support-assistant) | Python (이 폴더) | 메모 |
| --- | --- | --- |
| `@RestController` + `@RequestMapping` | `APIRouter(prefix=...)` | |
| 생성자 주입 (`@RequiredArgsConstructor`) | `Depends(get_xxx)` | 테스트: `app.dependency_overrides` = `@MockBean` |
| `@Configuration` + `@Bean` (싱글톤) | `dependencies.py` + `@lru_cache` | |
| `@ConfigurationProperties` + `application.yml` | `common/config.py` (`Settings` dataclass, 환경변수) | |
| record DTO + Bean Validation (`@NotBlank`) | Pydantic `BaseModel` + `AfterValidator` | 검증 실패: Spring **400**, FastAPI **422** |
| `@RestControllerAdvice` + `ProblemDetail` | `@app.exception_handler` + `application/problem+json` | |
| JPA 엔티티 + `JpaRepository` | psycopg 3 + SQL 함수 (`repository.py`) | ORM 없이 SQL 을 직접 |
| `@Transactional` / `TransactionTemplate` | `with conn.transaction():` | 경계가 원래 코드에 보인다 (프록시 없음) |
| `open-in-view: false` | 연결을 `with db.connection()` 블록 안에서만 | LLM 호출 전에 블록을 끝낸다 |
| HikariCP | (없음 → 요청마다 연결) | 운영은 `psycopg_pool` |
| `ddl-auto: update` + `ApplicationRunner` | `lifespan` 에서 `CREATE ... IF NOT EXISTS` + 샘플 | |
| `RestClient` / JDK `HttpClient.ofLines()` | `httpx.Client.post` / `httpx.Client.stream().iter_lines()` | SDK 없이 |
| `LlmClient` 인터페이스 + default 메서드 | `LlmClient(ABC)` + 기본 구현 메서드 | |
| `stream(req, Consumer<String> onToken)` | `stream(req) -> Generator[str, None, LlmResult]` | `result = yield from ...` |
| `SseEmitter` + 가상 스레드 | `StreamingResponse` + 동기 제너레이터 (스레드 풀) | |
| Tomcat 워커 스레드 | `def` 핸들러 → AnyIO 스레드 풀 (기본 40) | `async def` 는 이벤트 루프 |
| JUnit 5 + AssertJ | pytest (`assert`) | 한글 함수 이름도 된다 |
| `Clock` Bean (step04) | `today: Callable[[], date] = date.today` 주입 | 테스트는 `lambda: date(2026, 12, 3)` |
| Spring AI `@McpTool` + 자동 설정 (step05) | `mcp` SDK `@mcp_server.tool()` + 라우트·세션 관리자를 직접 붙임 | 없는 데이터: Spring 은 예외 메시지 그대로, Python 은 `ToolError` 로 감싸야 보인다 |
| `Optional<Chunk>` | `Chunk \| None` | |
| `JdbcTemplate` + `?::vector` (step06) | psycopg `%s::vector` + `'[...]'` 문자열 | pgvector 어댑터 패키지 없이 |
| `TransactionTemplate` 로 임베딩을 트랜잭션 밖에 (step06) | 임베딩 → `with conn.transaction():` 순서 | |
| `JdbcTemplate` named 파라미터 (step07 검색 SQL) | psycopg `%(이름)s` + dict | tsquery 문자열도 바인딩 |
| `@RequestHeader("X-User-Role")` (step07) | `Header()` 를 `Depends(user_role)` 로 | 모르는 값은 400 |
| `LinkedHashMap` 으로 RRF 합치기 (step07) | `dict` (넣은 순서 유지) + `sorted(reverse=True)` (안정 정렬) | 동점은 먼저 들어온 순서 |
| 가드레일 `Pattern.compile` 상수 + 순수 static 메서드 (step08) | `re.compile` 모듈 상수 + 함수 (`guardrails.py`) | 정규식 문자열은 06 그대로 (Java 는 `\\d`) |
| `@Tag("eval")` JUnit / 별도 main (step08 평가) | `python -m eval.run_eval` (`eval/` 는 `testpaths` 밖) | 기본 테스트에 LLM 평가를 넣지 않는다 |
| record 의 `withXxx` 복사 | Pydantic `model_copy(update={...})` (step08: 가린 문의) | 원본 객체는 그대로 |
| enum | `StrEnum` | |
| Actuator + `micrometer-registry-prometheus` → `/actuator/prometheus` (step09) | `prometheus_client` + `GET /metrics` 직접 | 이름 규칙 변환 없음: 08 이름을 그대로 적는다 |
| `MeterRegistry` Bean (하나) | `SupportMetrics` (`CollectorRegistry()` 를 앱마다, `app.state.metrics`) | 전역 `REGISTRY` 를 쓰면 테스트끼리 카운터가 섞인다 |
| Actuator health groups `/actuator/health/liveness`·`/readiness` | `GET /health/live`·`/health/ready` (`/health` = ready) | ready 는 `asyncio.gather` 로 병렬, 타임아웃 3초 |
| `HealthIndicator` | `HealthChecker` (httpx `AsyncClient` + DB 는 `asyncio.to_thread`) | |
| logback JSON encoder / `StructuredArguments` | 로거 `app.ops.draft` 에 `json.dumps` 한 줄 | 패키지 추가 없이 |
| bootJar + JRE 이미지 | `pip install --prefix` 단계 → slim 실행 단계 | 이미지 287MB |

## Spring 과 다른 점 (일부러 / 어쩔 수 없이)

- **Claude 구현체 없음**: `LlmClient` 자리는 같지만 구현은 자체 LLM 하나. 비교용 Claude 클라이언트는 실습 과제로 남김.
- **연결 풀 없음**: 이 conda env 에 `psycopg_pool` 이 없어서 요청마다 연결. 패키지 추가는 루트 `requirements.txt` 절차를 따라야 해서 이 폴더에서는 안 했다.
- 검증 실패가 **422** (FastAPI 기본). AI 응답 오류(잘림·분류 JSON 깨짐)도 422 라 상태 코드만으로는 구분이 안 된다 → 본문(`detail` 배열 vs `problem+json`)으로 구분.
- SSE `data:` 뒤에 공백 한 칸을 넣는다 (규격상 받는 쪽이 한 칸을 지우므로, 토큰 앞 공백 보존용). [step02](support-assistant/steps/step02-sse-streaming.md#4-sse-형식-data-뒤-공백-한-칸) 참고.
