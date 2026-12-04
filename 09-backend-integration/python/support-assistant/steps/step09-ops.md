# Step 09 (Python). 운영 — 지표 · 헬스체크 · 구조화 로그 · Docker

> 목표: 지금까지 만든 초안 서비스를 **운영할 수 있게** 한다. "잘 돌고 있나, 느려졌나, 어디가 죽었나" 를 숫자(지표)·헬스체크·로그로 답하고, 컨테이너 이미지로 띄운다.
> 지표 이름·라벨·버킷은 [08 support_service.py](../../../../08-integration/service/support_service.py) 와 **글자까지 같다** → [07 알림 규칙 alerts.yml](../../../../07-llmops/monitoring/alerts.yml)·대시보드를 이 앱에 그대로 붙일 수 있다. Spring·Node step09 와 같은 명세.
> Python 판에서 달라지는 점: Actuator 같은 자동 설정이 없어서 `/metrics`·`/health/*` 를 **직접** 연다. 대신 이름 변환 규칙이 없어 08 이름을 그대로 적는다 (Spring 은 Micrometer 가 `llm.requests` → `llm_requests_total` 로 바꾼다).
> 선행: [step08](step08-eval-guardrail.md), [07 LLMOps](../../../../07-llmops/README.md) (지표·알림·카오스 훈련), [08 DESIGN](../../../../08-integration/DESIGN.md) ("옮길 때 꼭 지킬 것" 5·6) · 실습: [연습장 step09](../../practice/README.md) (결과 → 지표 라벨, 테스트 7개)

> 📌 노트 인용 — [rag-support-assistant.md](../../../../docs/notes/rag-support-assistant.md#결론)
>
> 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
> ├ 임베딩 API 로 질문을 벡터로 변환 · ├ PostgreSQL + pgvector 로 관련 문서 조각 검색 · └ 질문과 문서 조각을 LLM 에 전달
>
> | 노트의 구성 요소 | 배우는 단계 |
> | --- | --- |
> | 로그, 비용, 캐싱, 배포 | 07 |
>
> → 노트의 세 의존성(**임베딩 API · pgvector · LLM**)이 그대로 readiness 의 세 검사다. 07 에서 Python 으로 배운 로그·지표·배포를 이 앱에 옮긴다.

## 용어 한 줄씩

- **지표 (metric)**: 숫자로 된 운영 기록. 카운터(계속 늘어나는 수: 요청 수, 토큰 수)와 히스토그램(시간 분포: "5초 안에 끝난 요청이 몇 개").
- **Prometheus**: 앱의 `/metrics` 를 몇 초마다 긁어 가서 저장하고, 알림 규칙을 계산하는 서버. 형식은 `이름{라벨="값"} 숫자` 텍스트.
- **라벨 (label)**: 같은 지표를 나누는 꼬리표. `llm_requests_total{outcome="search_error"}` = 검색 실패로 끝난 요청 수.
- **`increase(x[2m])`**: 최근 2분 동안 x 가 얼마나 늘었나. 07 알림 규칙이 이걸로 "오류가 생겼나" 를 본다.
- **liveness / readiness**: "프로세스가 살아 있나" (아니면 재시작) / "지금 요청을 받아도 되나" (아니면 트래픽만 뺌). Spring Actuator 의 health groups 와 같다.
- **구조화 로그**: 사람이 읽는 문장 대신 **필드가 정해진 한 줄** (여기선 JSON). 로그 수집기에서 `outcome="search_error"` 처럼 검색할 수 있다.
- **멀티 스테이지 빌드**: Dockerfile 안에서 "설치용 이미지" 와 "실행용 이미지" 를 나눠, 실행 이미지에 설치 도구·캐시가 안 남게 하는 방법.

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    subgraph APP["support-assistant (step00~08)"]
        R["router<br/>POST .../draft, .../draft/stream"] --> S["AssistantService<br/>order → search → llm → 가드레일"]
    end
    subgraph S09["step09: 운영 (이번 step)"]
        OBS["DraftObservation<br/>단계별 시간 · TTFT"] --> M["SupportMetrics<br/>(앱마다 CollectorRegistry)"]
        OBS --> LOG["JSON 로그 한 줄<br/>app.ops.draft"]
        M --> MET["GET /metrics"]
        H["HealthChecker<br/>llm · embedding · db (병렬, 3초)"] --> RDY["GET /health/ready (= /health)"]
        LIVE["GET /health/live<br/>(의존성 안 봄)"]
        D["Dockerfile<br/>build → slim, non-root, :8092"]
    end
    S --> OBS
    PROM["Prometheus + 07 alerts.yml"] -. "긁어 감" .-> MET
    DOCKER["HEALTHCHECK"] -. "liveness 만" .-> LIVE
    LB["로드밸런서 / k8s readinessProbe"] -. "readiness" .-> RDY
    NEXT["다음: 세 언어 비교 · 프론트 연동"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    class OBS,M,LOG,MET,H,RDY,LIVE,D done
```

### 구조

```mermaid
classDiagram
    direction LR
    class SupportMetrics {
        <<app/ops/metrics.py>>
        registry: CollectorRegistry
        requests: Counter llm_requests_total~outcome~
        step_seconds: Histogram support_step_seconds~step~
        ttft_seconds, request_seconds: Histogram
        tokens: Counter llm_tokens_total~kind~
        violations: Counter guardrail_violations_total~rule~
        +render() bytes, content_type
        +observe(ticket_id, stream) DraftObservation
    }
    class DraftObservation {
        steps: dict, stage, ttft
        +step(name) contextmanager
        +first_token()
        +finish(DraftResponse)
        +fail(exception)
        +cancel()
    }
    class outcome_of {
        <<function>>
        DraftResponse | 예외 → ok·no_doc·needs_review·search_error·llm_error·None
    }
    class HealthChecker {
        <<app/ops/health.py>>
        +readiness() (up, body)
        -_model(http, base_url, model)
        -_db()
    }
    class ops_router {
        <<app/ops/router.py>>
        GET /metrics
        GET /health, /health/live, /health/ready
    }
    class AssistantService {
        +draft(ticket_id, role)
        +stream_draft(ticket_id, role)
        +context(ticket_id, role, obs)
        -_generate(request, obs) 스트리밍 + TTFT
    }
    AssistantService --> SupportMetrics : metrics=app.state.metrics
    AssistantService --> DraftObservation
    DraftObservation --> outcome_of
    ops_router --> SupportMetrics
    ops_router --> HealthChecker
```

## 흐름

```
POST /assistant/tickets/{id}/draft          (stream 도 같은 측정)
  obs = metrics.observe(id)
  with obs.step("order"):  문의(가림) → 주문 → 사실 → 검색어
  with obs.step("search"): 검색 (실패 → SearchUnavailableError)
  관련성 문턱 미만 → no_doc (LLM 안 부름)
  with obs.step("llm"):    LlmClient.stream → 첫 조각에서 obs.first_token() = TTFT   ← draft 도 안에서는 스트리밍
  가드레일 → DraftResponse
  성공: obs.finish(resp) → llm_requests_total{outcome} +1, 토큰, 위반 rule 마다 +1, llm_request_seconds, JSON 로그 INFO
  예외: obs.fail(e)      → search_error / llm_error 면 +1 (404·400 은 안 셈), JSON 로그 (stage, error, cause)
  스트림 중간 끊김: obs.cancel() → 세지 않음, 로그만

GET /health/ready → asyncio.gather(
     GET {LLM}/models 에 qwen2.5:7b 있나, GET {임베딩}/models 에 bge-m3 있나, SELECT count(*) FROM support_py.document_chunk)
   하나라도 down → 503 {"status": "DOWN", "checks": {...}}
GET /health/live  → 200 {"status": "UP"} (아무것도 안 찌른다)
```

## 추가 / 변경한 파일

| 파일 | 역할 | Spring 대응 |
| --- | --- | --- |
| `app/ops/metrics.py` (새) | `SupportMetrics` (지표 정의 + 라벨 0 초기화), `outcome_of`, `DraftObservation` (단계 시간·TTFT·JSON 로그) | `MeterRegistry` + `Timer`/`Counter` |
| `app/ops/health.py` (새) | `HealthChecker` — LLM·임베딩 `/models`, DB 조각 수. 병렬, 3초 | `HealthIndicator` |
| `app/ops/router.py` (새) | `GET /metrics`, `/health`, `/health/live`, `/health/ready` (async def) | Actuator 엔드포인트 |
| `app/assistant/service.py` | 단계 측정(`obs.step`), `_generate` (스트리밍 + TTFT), 성공·실패·끊김 기록. `draft()` 도 안에서는 `stream()` | `AssistantService` |
| `app/assistant/guardrails.py` | `OUTPUT_RULES` (6규칙 이름 — 0 초기화용) | |
| `app/dependencies.py` | `get_metrics` (`app.state.metrics`), `get_assistant_service(metrics=Depends)`, `get_health_checker` | `@Bean` |
| `app/main.py` | `app.state.metrics = SupportMetrics()`, ops 라우터, **`logging.basicConfig(force=True)`** (아래 핵심 4) | |
| `app/rag/retriever.py` | 검색 로그에서 `query=` (가린 문의 본문) 를 INFO → DEBUG 로 | |
| `Dockerfile`, `.dockerignore` (새) | 멀티 스테이지, 태그+다이제스트 고정, non-root(UID 10001), HEALTHCHECK = liveness | Dockerfile / Jib |
| `requirements.txt` (새, 자동 생성) | 이미지 전용: 루트 lock 에서 이 앱에 필요한 36개만 (버전 그대로) | `gradle.lockfile` 의 runtimeClasspath |
| `scripts/gen_requirements.py` (새) | 위 파일 생성기 (설치된 메타데이터로 하위 의존성 추적, 버전은 루트 lock) | |
| `tests/test_ops.py` (새, 19개) | 라벨 0, 버킷, outcome 별 +1 (성공·검색 실패·LLM 실패 3종·no_doc·needs_review·스트림), 404·400 안 셈, 위반 rule, 0→1 실제 출력, JSON 로그에 본문·PII 없음, 로그 형식, 헬스(가짜 HTTP 서버: 모델 있음/없음/연결 거부, chunks=0, DB 예외, liveness) | `*Test` |

패키지 추가 없음 (`prometheus_client` 는 루트 `requirements.txt` 에 이미 있다).

## 핵심 포인트

> **step10 에서 바뀜 (2026-12-04) — readiness 의 503 은 db 만.** 상담원 화면을 붙여 부하(평균 700+)에서 돌려 보니 Ollama 목록 조회가 3초를 넘어 ready 가 503 인데, 앱은 그동안 초안을 정상으로 만들었다. LLM·임베딩은 **모든 인스턴스가 같이 쓰는** 외부 의존성이라, 이걸 readiness 에 걸면 LLM 하나가 흔들릴 때 모든 인스턴스가 트래픽에서 빠져 AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유). 그래서 지금은 llm·embedding 이 down 이면 **200 `UP` + `"degraded": ["llm"]`**, db 가 down 일 때만 503. 초안 요청은 여전히 개별로 503 + `stage` 로 실패하고, LLM 장애는 지표(`llm_error`)·알림과 `degraded` 로 본다. 아래 표·실측의 "503" 은 바꾸기 전(2026-12-03) 기록이다. → [step10](../../../frontend/README.md)
>
> **step10 후속 (2026-12-04 저녁) — DB 장애.** 기동 때 DB 가 없으면 세 언어 모두 12~17초 안에 종료(fail fast, 정상) → 09 compose 에 `restart: unless-stopped`. 운영 중 DB 가 죽으면 일반 요청은 이제 세 언어 모두 **503 + `stage: "db"`** (전에는 500). Python 은 DB 장애가 text/plain `Internal Server Error` 였다 → `psycopg.OperationalError` 핸들러 + 처리 못 한 예외도 500 Problem Details (`tests/test_db_errors.py`). → [step10 후속 3](../../../frontend/README.md#3-db-장애--기동-때와-운영-중을-나눠-본다-컨테이너-실측)

### 1. 지표 이름을 08 과 글자까지 맞추는 이유 — 알림·대시보드 재사용

- 07 의 알림 규칙은 **이름으로** 지표를 찾는다: `increase(llm_requests_total{outcome=~"llm_error|search_error|mcp_error"}[2m]) > 0`, `histogram_quantile(0.95, … llm_request_seconds_bucket …) > 60`. 이름·라벨 값·버킷이 하나라도 다르면 규칙이 **조용히 아무것도 안 잡는다** (에러도 안 난다).
- 그래서 세 언어가 같은 이름을 쓴다. Prometheus 설정에서 `targets` 만 `:8090`/`:8091`/`:8092` 로 바꾸면 같은 대시보드·알림이 그대로 붙는다. 모델을 바꿀 때(07 model-swap) 비교 기준도 같아진다.
- `mcp_error` 는 뺐다: 이 앱은 문의·주문을 MCP 서버가 아니라 **자기 DB** 에서 읽는다. alerts.yml 의 `|mcp_error` 는 남아 있어도 해가 없다 (없는 라벨은 그냥 안 맞는다).
- 버킷 `0.5 … 300` 초: 7B 모델 초안은 수 초~수 분. 기본 버킷(0.005~10초)이면 느린 요청이 전부 `+Inf` 에 몰려 p95 를 못 구한다.

### 2. 라벨 0 초기화 — 첫 오류부터 알림이 울리게

- prometheus_client 는 `labels("search_error")` 를 처음 부를 때 그 시계열을 만든다. 기동 후 첫 검색 실패 때 처음 만들면 Prometheus 에는 "없음 → 1" 로 보이고 `increase()` 는 **0** 이다 (앞 값이 없으니). 07 카오스 훈련에서 실제로 첫 장애에 알림이 안 울렸다 (DESIGN 6).
- 그래서 `SupportMetrics()` 생성자에서 outcome 5개, step 3개, kind 2개, rule 6개를 **미리** 만든다 → 기동 직후 `/metrics` 에 `llm_requests_total{outcome="search_error"} 0.0` 이 보인다 → 장애 훈련에서 0 → 1.
- **레지스트리는 앱마다 하나** (`CollectorRegistry()`). 기본 전역 `REGISTRY` 를 쓰면 (1) 같은 이름을 두 번 만들 때 `Duplicated timeseries` 에러, (2) 테스트끼리 카운터가 섞인다. 테스트는 `app.state.metrics = SupportMetrics()` 로 새로 끼운다 (Spring 의 `SimpleMeterRegistry` 를 테스트마다 새로 만드는 것과 같다).
- 주의: 카운터는 **프로세스 메모리**에 있다. `uvicorn --workers 4` 로 띄우면 4개 프로세스가 각자 세고, `/metrics` 는 그중 아무 하나의 값을 보여 준다 (prometheus_client 의 multiprocess 모드가 따로 있다). 그래서 이미지는 worker 1개로 띄우고, 늘릴 때는 **컨테이너 수**로 늘린다 (Prometheus 가 인스턴스별로 긁어 합친다). 재시작하면 0 부터 — `increase()`/`rate()` 는 재시작(카운터 리셋)을 알아서 처리한다.

### 3. liveness ≠ readiness — 재시작 루프 방지

| | liveness `/health/live` | readiness `/health/ready` (= `/health`) |
| --- | --- | --- |
| 묻는 것 | 프로세스가 요청을 받나 | 지금 초안을 만들 수 있나 |
| 보는 것 | 아무것도 안 찌름 | LLM `/models`·임베딩 `/models`·DB 조각 수 (병렬, 3초) |
| 실패하면 | **재시작** (Docker HEALTHCHECK, k8s livenessProbe) | **트래픽만 뺌** (로드밸런서, k8s readinessProbe) |
| Spring | `/actuator/health/liveness` | `/actuator/health/readiness` |

- LLM 이 죽었다고 앱을 재시작하면? 재시작해도 LLM 은 안 살아난다. 오히려 기동 중에 또 실패 → 또 재시작 (재시작 루프) → 그동안 문의 조회·등록 같은 **AI 와 무관한 기능까지** 같이 죽는다. 의존성 장애는 readiness 로만 알린다.
- 그래서 Dockerfile 의 `HEALTHCHECK` 는 `/health/live` 를 부른다. 08 Dockerfile 은 `/health` (의존성 포함) 를 불렀다 — 그 차이가 이번 step 의 요점이다.
- **"서버는 떴는데 모델이 없음"** 도 down 이다: Ollama 는 살아 있어도 `ollama pull` 을 안 했거나 vLLM 이 다른 모델을 올렸으면 초안이 404/502 로 실패한다. 그래서 `/models` 목록에 설정 모델이 있는지 본다 (Ollama 는 `bge-m3` 를 `bge-m3:latest` 로 돌려주므로 둘 다 인정).
- DB 조각 수가 0 이면 **UP + 경고**: 문서를 아직 안 넣은 것은 기능 저하(초안이 "찾지 못" 으로 나감)이지 장애가 아니다. 0 을 DOWN 으로 보면 문서 등록 전 첫 배포가 영원히 not ready 가 되어 `POST /documents/sample` 도 못 부른다.
- 헬스 라우트는 `async def`: 초안 요청(`def` → 스레드 풀 40개)이 스레드를 다 잡고 있어도 헬스체크는 이벤트 루프에서 바로 답한다. 검사 셋은 `asyncio.gather` (DB 는 psycopg 동기라 `asyncio.to_thread`).

### 4. 구조화 로그 — 요청마다 한 줄, 본문은 넣지 않는다

실측 두 줄 (아래 "실제로 돌려본 결과" 에서, 줄바꿈만 넣음):

```json
{"event": "draft", "ticket": 2, "stream": true, "outcome": "needs_review", "model": "qwen2.5:7b", "inputTokens": 839, "outputTokens": 281,
 "steps": {"order": 0.038, "search": 0.166, "llm": 46.389}, "ttft": 5.972, "total": 46.604, "needsReview": true,
 "violations": ["password_request"], "stage": null, "error": null, "cause": null}
{"event": "draft", "ticket": 1, "stream": false, "outcome": "search_error", "model": null, "inputTokens": 0, "outputTokens": 0,
 "steps": {"order": 0.145}, "ttft": null, "total": 0.152, "needsReview": false,
 "violations": [], "stage": "search", "error": "SearchUnavailableError", "cause": "EmbeddingUnavailableError"}
```

- 성공·실패 모두 **같은 키** (실패면 `stage`, `error` = 예외 클래스, `cause` = 원인 클래스 — 예: `SearchUnavailableError` / `EmbeddingUnavailableError`). 예외 **메시지**는 안 넣는다: 검색어(= 문의 본문)가 섞일 수 있다.
- 문의 본문·초안 본문·이름·전화번호는 넣지 않는다. 로그는 수집기·백업으로 퍼져서 나중에 지우기 어렵다 (공공 환경이면 개인정보 처리 기록 대상). 같은 이유로 step07 부터 INFO 로 찍던 검색 로그의 `query=` 를 DEBUG 로 내렸다.
- **고친 버그 (step06 에서 발견)**: uvicorn 으로 띄우면 앱 로그에 시각·레벨이 없었다. 원인은 import 순서: `app/assistant/mcp/tools.py` 의 `MCPServer(...)` 생성자가 mcp SDK 의 `configure_logging` → `logging.basicConfig(format="%(message)s")` 를 **먼저** 부른다. `basicConfig` 는 루트에 핸들러가 이미 있으면 아무것도 안 하므로 `main.py` 의 형식이 무시됐다. → `basicConfig(..., force=True)` (기존 루트 핸들러를 지우고 다시). 테스트 `test_앱_로그_형식에_시각과_레벨이_있다`.

### 5. 404·400 은 장애가 아니다 — 무엇을 셀지 정하는 것도 설계

- `outcome_of(결과 또는 예외)` 한 함수가 라벨을 정한다 (연습장 step09):
  - `SearchUnavailableError` → `search_error`
  - `LlmUnavailableError`(503)·`LlmServerError`(502)·`AiResponseError`(잘림·거절 422) → `llm_error`
  - `NotFoundError`(404)·`BadRequestError`(400, 모르는 `X-User-Role`)·처음 보는 예외 → **세지 않음**
  - 결과: `model == ""` (LLM 안 부름) → `no_doc` (인젝션 의심으로 needsReview 여도 먼저), needsReview → `needs_review`, 나머지 `ok`
- 사용자가 없는 문의 번호를 눌렀다고 `LlmErrors` (critical) 알림이 새벽에 울리면 안 된다. 사용자 오류는 HTTP 접근 로그(4xx 비율)로 따로 본다.
- `llm_request_seconds` 에도 404 는 안 넣는다: 0.01초짜리 요청이 섞이면 p95 가 실제보다 좋아 보인다.
- `support_step_seconds` 는 **성공한 단계만** (08 과 같다). 실패는 outcome 으로 센다.
- 한계: 문의 조회 단계의 DB 장애(psycopg 예외 → 500, step10 후속부터 HTTP 는 503 `stage: "db"`)는 지금 라벨 목록에 자리가 없어서 세지 않는다 (08 은 이 자리가 `mcp_error` 였다). 운영이면 `order_error` 를 추가할 자리 → 실습 과제.

### 6. draft 도 안에서는 스트리밍으로 — TTFT 를 두 API 모두에서

- 명세: "draft 와 stream 둘 다 기록". 한 번에 받는 호출(`stream: false`)은 첫 토큰 시각을 알 수 없다. 08 처럼 `draft()` 도 안에서 `LlmClient.stream()` 을 끝까지 읽고 전체 텍스트를 쓴다 → 응답 모양은 그대로, TTFT 를 잰다.
- 덤: httpx 읽기 타임아웃(`LOCAL_LLM_TIMEOUT`)이 "전체 생성 시간" 이 아니라 "조각 사이 간격" 이 된다 → 부하가 클 때 긴 초안이 타임아웃으로 잘리는 일이 줄어든다 (첫 조각까지는 여전히 이 시간 안에 와야 한다).
- 스트리밍을 못 하는 구현체(테스트 가짜 등)는 `LlmClient.stream()` 기본 구현 = `generate()` 한 조각 → 그대로 동작한다.

### 7. Docker — 작게, root 아니게, 같은 버전으로

- **빌드 컨텍스트 = `support-assistant/` 폴더**. 루트 `requirements.lock.txt` (75개: openai, anthropic, 노트북용 패키지 등) 대신 **앱 전용 `requirements.txt`** (36개) 를 쓴다. 이 파일은 `scripts/gen_requirements.py` 가 만든다: 앱이 import 하는 7개(fastapi, uvicorn, httpx, psycopg[binary], pydantic, mcp, prometheus-client)에서 시작해 설치된 패키지 메타데이터로 하위 의존성을 따라가고(리눅스 기준 마커), **버전은 루트 lock 값 그대로**. lock 에 없는 패키지가 나오면 멈춘다 → 루트 절차([docs/python-packages.md](../../../../docs/python-packages.md))를 먼저.
- 멀티 스테이지: 1단계에서 `pip install --prefix=/install --only-binary=:all:` → 2단계(slim)에 `/install` 만 복사. pip 캐시·빌드 흔적이 실행 이미지에 없다. `--only-binary` = 휠이 없으면 컴파일러를 찾지 말고 실패.
- 베이스: `python:3.12.16-slim@sha256:…` — **태그 + 다이제스트**. `3.12-slim` 은 날마다 다른 이미지일 수 있다 (재현 불가). 개발 conda env 와 같은 3.12.16.
- non-root: UID 10001 `app` 사용자. 앱 코드는 root 소유 (실행 사용자가 코드를 못 고친다).
- 설정은 환경변수: `DATABASE_URL`, `LOCAL_LLM_BASE_URL`, `EMBEDDING_BASE_URL` 의 이미지 기본값은 `host.docker.internal` (Docker Desktop 에서 호스트를 가리키는 이름). 운영에서는 `-e` 로 덮어쓴다.
- 한계: DB 가 꺼진 채로 컨테이너를 띄우면 lifespan(테이블 생성)이 실패해서 프로세스가 끝난다 → 재시작 정책(`--restart`)에 맡긴다. 08 은 "시작은 막지 않고 /health 가 DOWN" 이었다. 이 앱은 기동 때 스키마를 만들기 때문에 그대로 두었다 (운영이면 스키마는 Flyway 같은 별도 단계).

## 실행 & 확인

```bash
cd 09-backend-integration/python/support-assistant
uvicorn app.main:app --port 8092
curl -s localhost:8092/health/live                    # {"status":"UP"}
curl -s localhost:8092/health/ready | jq              # 셋 다 ok 면 200, 하나라도 down 이면 503
curl -s localhost:8092/metrics | grep -E '^llm_requests_total|^guardrail'

# Docker (이 폴더가 빌드 컨텍스트)
docker build -t support-assistant-py:step09 .
docker run -d --name py09-app -p 8092:8092 support-assistant-py:step09
docker inspect py09-app --format '{{.State.Health.Status}}'    # healthy (liveness)
curl -s -X POST localhost:8092/assistant/tickets/1/draft | jq '{model, needsReview, violations}'
docker logs py09-app 2>&1 | grep app.ops.draft                 # 요청마다 JSON 한 줄
docker rm -f py09-app

# 장애 훈련: 임베딩 서버를 닫힌 포트로
docker run -d --name py09-down -p 8092:8092 -e EMBEDDING_BASE_URL=http://host.docker.internal:59997/v1 support-assistant-py:step09
curl -s -w '%{http_code}\n' localhost:8092/health/ready
curl -s localhost:8092/metrics | grep 'outcome="search_error"'       # 0.0
curl -s -X POST localhost:8092/assistant/tickets/1/draft             # 503 stage=search
curl -s localhost:8092/metrics | grep 'outcome="search_error"'       # 1.0
docker rm -f py09-down

python -m pytest                                    # 단위 테스트 (LLM·DB 없이)
```

## 실제로 돌려본 결과 (2026-12-03)

qwen2.5:7b + bge-m3 (Ollama, 호스트). DB = 루트 compose PostgreSQL :5433 (샘플 4문서 17조각은 step06 에서 등록된 상태). 앱은 **Docker 컨테이너**로 (`support-assistant-py:step09`, `-p 8092:8092`). PC 부하 매우 높음 (load average 약 130~180, Spring·Node 의 같은 step09 작업과 Ollama·Docker 를 나눠 씀).

### Docker 이미지

| 항목 | 결과 |
| --- | --- |
| 빌드 | `docker build -t support-assistant-py:step09 .` **41초** (그중 `pip install` 21.8초, 베이스는 로컬에 있던 다이제스트) |
| 크기 | **287MB** (`docker images`). 베이스 `python:3.12-slim` 203MB + 패키지 층 **64.8MB** + 앱 287kB + 문서 29kB. 참고: 08 이미지(루트 lock 75개 전부) 479MB |
| 패키지 | 앱 전용 `requirements.txt` 36개 (루트 lock 75개 중), 전부 휠로 설치 (`--only-binary=:all:` 통과 — 컴파일 없음) |
| 사용자 | `docker exec py09-app id` → `uid=10001(app) gid=10001(app)` |
| HEALTHCHECK | `healthy` — 임베딩 서버가 죽은 장애 훈련 컨테이너도 **healthy** (liveness 는 의존성을 안 본다 → 재시작 안 됨) |
| 로그 형식 | 컨테이너 로그에 `2026-12-03 12:37:28,234 INFO [MainThread] app.main - guardrail leak markers=…` (시각·레벨 나옴 = force=True 수정 확인. 컨테이너 시계는 UTC) |

### 헬스체크

```
GET /health/ready   (정상)                 → 200, 0.84초
{"status":"UP","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"}}

GET /health/ready   (임베딩 = 닫힌 포트 59997) → 503, 0.32초
{"status":"DOWN","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"down: ConnectError"}}
GET /health/live    (같은 컨테이너)          → 200 {"status":"UP"}
```

- 임베딩 `bge-m3` 는 Ollama 목록에 `bge-m3:latest` 로 나온다 → `:latest` 를 같이 인정하지 않았으면 정상인데도 DOWN 이었다 (테스트 `test_모델_이름_latest_처리`).

### 초안 1건 (컨테이너, `POST /assistant/tickets/1/draft`)

- 200, **81.7초**. `model qwen2.5:7b`, 토큰 1032/264, `needsReview: false`, 위반 0건. 사실은 맞게 씀 ("결제 후 7일이 지나도 출고되지 않으면 배송비 없이 주문을 취소하실 수 있습니다").
- 단 첫 줄에 "걱정 **yourselves** 하실 것 같습니다" — 영어 단어 섞임. step08 에서 본 라틴 문자 미탐(`foreign_script` 는 한자·가나·키릴·태국·아랍만)이 그대로다 → 위반 0건, `ok` 로 세어졌다. **지표가 "ok" 라고 품질이 보장되는 건 아니다** (평가셋·샘플 검토가 따로 필요한 이유).
- 로그 한 줄 (그대로):

```
2026-12-03 12:39:02,000 INFO [AnyIO worker thread] app.ops.draft - {"event": "draft", "ticket": 1, "stream": false, "outcome": "ok", "model": "qwen2.5:7b", "inputTokens": 1032, "outputTokens": 264, "steps": {"order": 0.042, "search": 8.607, "llm": 72.949}, "ttft": 35.042, "total": 81.61, "needsReview": false, "violations": [], "stage": null, "error": null, "cause": null}
```

- 단계별로 보면 LLM 73초 중 **첫 조각까지 35초** (Ollama 를 세 언어가 나눠 써서 대기열), 검색 8.6초는 대부분 질문 임베딩(`embedding … elapsedMs=8554`). 지표만 보고도 "느린 건 LLM 대기열" 을 가를 수 있다.

### `/metrics` 실제 출력 (위 초안 1건 뒤, 발췌)

```
llm_requests_total{outcome="ok"} 1.0
llm_requests_total{outcome="no_doc"} 0.0
llm_requests_total{outcome="needs_review"} 0.0
llm_requests_total{outcome="search_error"} 0.0
llm_requests_total{outcome="llm_error"} 0.0
llm_tokens_total{kind="input"} 1032.0
llm_tokens_total{kind="output"} 264.0
support_step_seconds_count{step="order"} 1.0
support_step_seconds_sum{step="order"} 0.042019874999823514
support_step_seconds_count{step="search"} 1.0
support_step_seconds_sum{step="search"} 8.607414878999407
support_step_seconds_count{step="llm"} 1.0
support_step_seconds_sum{step="llm"} 72.94937086599748
llm_ttft_seconds_count 1.0
llm_ttft_seconds_sum 35.0418842250001
llm_request_seconds_bucket{le="60.0"} 0.0
llm_request_seconds_bucket{le="120.0"} 1.0
llm_request_seconds_bucket{le="300.0"} 1.0
llm_request_seconds_bucket{le="+Inf"} 1.0
guardrail_violations_total{rule="password_request"} 0.0
guardrail_violations_total{rule="claimed_action"} 0.0
guardrail_violations_total{rule="foreign_script"} 0.0
guardrail_violations_total{rule="internal_leak"} 0.0
guardrail_violations_total{rule="invented_contact"} 0.0
guardrail_violations_total{rule="placeholder"} 0.0
```

- 버킷 `le` 는 `0.5 1.0 2.0 5.0 10.0 20.0 30.0 60.0 120.0 300.0 +Inf` (08 과 같음). 81.6초 요청이 `le="120.0"` 부터 잡혔다.
- `*_created` 시계열(카운터가 만들어진 시각)도 같이 나온다 — prometheus_client 기본값이고 08 도 같다. 알림 규칙에는 영향 없음.

### 장애 훈련 — 임베딩 서버를 닫힌 포트로 (07 카오스 훈련 축소판)

`docker run … -e EMBEDDING_BASE_URL=http://host.docker.internal:59997/v1` (59997 은 `lsof` 로 아무도 안 듣는 것을 확인).

| 순서 | 결과 |
| --- | --- |
| 기동 직후 `/metrics` | `llm_requests_total{outcome="search_error"} 0.0` ← 라벨이 **미리** 있다 |
| `/health/ready` | **503** `embedding: down: ConnectError` (db·llm 은 ok) |
| `/health/live`, Docker health | **200**, `healthy` (재시작 안 됨) |
| `POST .../tickets/1/draft` | **503** `{"title":"Service Unavailable", …, "stage":"search"}`, 0.23초 |
| `/metrics` | `search_error` **0.0 → 1.0** (라벨이 있어서 `increase()` 가 1 로 잡힌다 → 07 `LlmErrors` 가 첫 실패에 울릴 조건) |
| `POST .../draft/stream` | 200 + `event: error` `{"message": "문서 검색을 할 수 없습니다. …", "stage": "search"}` → `search_error` **1.0 → 2.0** (HTTP 200 이어도 지표는 장애로 센다) |
| `POST .../tickets/99999/draft` | 404 → `llm_requests_total` 변화 없음 (사용자 오류는 안 셈), 로그에는 `"outcome": null, "stage": "order", "error": "NotFoundError"` 한 줄 |
| `support_step_seconds_count` | order 2, **search 0**, llm 0 (실패한 단계는 시간 히스토그램에 안 넣는다) |

로그 (그대로):

```
2026-12-03 12:40:25,118 WARNING [AnyIO worker thread] app.ops.draft - {"event": "draft", "ticket": 1, "stream": false, "outcome": "search_error", "model": null, "inputTokens": 0, "outputTokens": 0, "steps": {"order": 0.145}, "ttft": null, "total": 0.152, "needsReview": false, "violations": [], "stage": "search", "error": "SearchUnavailableError", "cause": "EmbeddingUnavailableError"}
2026-12-03 12:40:25,119 ERROR [MainThread] app.common.errors - 문서 검색 실패: EmbeddingUnavailableError: 임베딩 서버 연결 실패: http://host.docker.internal:59997/v1 (ConnectError) (임베딩 서버·DB 상태 확인)
```

- `cause: EmbeddingUnavailableError` → runbook [05-db-search](../../../../07-llmops/runbook/05-db-search.md) 중에서도 "임베딩 서버" 쪽을 먼저 본다. 같은 장애에서 `/health/ready` 가 `embedding: down` 이라 둘이 서로 확인해 준다.

### 정상으로 되돌린 뒤 (같은 이미지, 기본 설정으로 새 컨테이너)

`/health/ready` 200 (셋 다 ok) → `POST /assistant/tickets/2/draft/stream` (로그인 문의) → 200, **46.6초**, token 이벤트 262개 + done.

| 지표 | 전 | 후 |
| --- | --- | --- |
| `llm_requests_total{outcome="needs_review"}` | 0.0 | **1.0** |
| `llm_requests_total{outcome="ok"}` | 0.0 | 0.0 |
| `llm_ttft_seconds_count` | 0.0 | **1.0** (sum 5.97초) |
| `llm_tokens_total{kind="input"}` / `{kind="output"}` | 0.0 / 0.0 | **839.0 / 281.0** |
| `guardrail_violations_total{rule="password_request"}` | 0.0 | **1.0** |

```
2026-12-03 12:42:04,723 INFO [AnyIO worker thread] app.ops.draft - {"event": "draft", "ticket": 2, "stream": true, "outcome": "needs_review", "model": "qwen2.5:7b", "inputTokens": 839, "outputTokens": 281, "steps": {"order": 0.038, "search": 0.166, "llm": 46.389}, "ttft": 5.972, "total": 46.604, "needsReview": true, "violations": ["password_request"], "stage": null, "error": null, "cause": null}
```

- `needs_review` 의 원인은 step08 에서 본 **같은 꼴의 오탐**: "비밀번호와 인증번호는 어떠한 경우에도 알려 드릴 수 없습니다. 비밀번호를 **알려주려고 한다면**, …" (evidence "비밀번호를 알려주"). 초안 자체는 정상 안내(5회 실패 → 30분 잠금 → 비밀번호 찾기). 이제 이 오탐이 `guardrail_violations_total{rule="password_request"}` 로 **숫자가 된다** → 07 `GuardrailViolations` 알림(10분에 2건 초과)이 오탐으로도 울릴 수 있다는 뜻. 규칙 개선은 step08 실습 과제 그대로.
- 로그에 `stream: true` — draft(한 번에)와 stream 이 같은 형식, 같은 지표로 들어간다.
- 컨테이너 재시작이라 카운터가 0 부터다 (훈련 컨테이너의 `search_error 2` 는 그 컨테이너와 함께 사라짐). Prometheus 로 긁고 있었다면 인스턴스 재시작으로 처리된다.
- 확인 뒤 컨테이너는 모두 지웠다 (`docker rm -f`). 이미지 `support-assistant-py:step09` 는 남겨 둠.

### 테스트

| 확인 | 결과 |
| --- | --- |
| `python -m pytest` | ✅ **119개** (기존 100 + `test_ops.py` 19 — 함수 17개, LLM 실패 3종은 parametrize) |
| 연습장 step09 | ✅ TODO 상태 7/7 실패 → `PRACTICE_SOLUTIONS=1` 7/7 통과 → TODO 파일 그대로 (연습장 전체: 정답 46 통과) |
| `py_compile` | ✅ app·tests·scripts·eval 전부 |

## 실습 과제

- [ ] 연습장(`python/practice`) step09: `outcome_of` + `ALL_OUTCOMES` (`python -m pytest tests/test_step09_outcome.py` 초록 7개)
- [ ] [07 alerts.yml](../../../../07-llmops/monitoring/alerts.yml) 을 이 앱에 붙여 보기: [07 prometheus.yml](../../../../07-llmops/monitoring/prometheus.yml) 의 `targets` 를 `host.docker.internal:8092` 로 바꾼 사본으로 Prometheus 를 띄우고, 장애 훈련(임베딩 닫힌 포트)에서 `LlmErrors` 가 **첫 실패에** firing 되는지. 그다음 `SupportMetrics` 의 0 초기화를 지우고 다시 — 언제 울리나?
- [ ] 모델 교체 때 볼 지표 정하기 ([07 model-swap](../../../../07-llmops/model-swap.md)): qwen2.5:7b → 다른 모델로 `LOCAL_LLM_MODEL` 을 바꾸면 `/health/ready` 는 무엇을 확인해 주나? 교체 전후로 비교할 것 — `llm_ttft_seconds`·`llm_request_seconds` p95, `llm_tokens_total{kind="output"}` 증가율, `guardrail_violations_total{rule="foreign_script"}`, `llm_requests_total{outcome="needs_review"}` 비율
- [ ] 문의 조회 단계의 DB 장애도 세기: `order_error` 라벨을 추가하면 어디를 고쳐야 하나 (`ALL_OUTCOMES`, `outcome_of`, 테스트, alerts.yml 의 정규식). 세 언어가 같이 바꿔야 하는 이유는?
- [ ] step08 의 `guardrail violation … evidence=…` 로그는 초안 조각(지어낸 전화번호 등)을 그대로 남긴다. 운영 로그로 괜찮을까? evidence 를 DEBUG 로 내리거나 가리는 쪽을 골라 보기
- [ ] `docker run --read-only --tmpfs /tmp` 로도 뜨는지 (쓰기 가능한 곳이 필요 없는 이미지인가)
- [ ] (생각해 보기) 헬스체크가 3초마다 Ollama `/models` 를 부른다. 앱 인스턴스가 20개면? readiness 주기·타임아웃을 어떻게 잡을까

## 다음

→ 09 마무리: 세 언어(Spring·Node·Python) 비교 — 같은 명세를 언어별로 옮기며 달랐던 점, 그리고 프론트(상담원 화면) 연동 — 📝 ([09 README](../../../README.md))

→ **step10 상담원 화면** (세 언어 공용 하나): [frontend/README.md](../../../frontend/README.md) — nginx 프록시 뒤에서 이 앱의 `/health/ready`·스트림·`done` 을 화면에 붙였다.
