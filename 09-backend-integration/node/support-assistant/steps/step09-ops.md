# Step 09 (Node). 운영 — 지표 · 헬스체크 · 구조화 로그 · Docker

> 목표: step08 까지 만든 앱을 **운영할 수 있는 모양**으로. 숫자로 보이고(`GET /metrics`), 의존성이 살아 있는지 물어볼 수 있고(`/health/ready`), 요청마다 남는 로그 한 줄로 원인을 좁힐 수 있고, 이미지 하나로 어디서나 띄운다.
> 선행: [step08](step08-eval-guardrail.md) (가드레일 → `needsReview`·`violations`), Python [07 LLMOps](../../../../07-llmops/README.md) (지표·알림·런북·카오스 훈련), [08 통합](../../../../08-integration/README.md) (`support_service.py` 지표 정의, `main.py` `/health`, `Dockerfile`), [08 DESIGN.md](../../../../08-integration/DESIGN.md) ("옮길 때 꼭 지킬 것" 5·6)
> 같은 내용 Spring 판: [step09](../../../spring/support-assistant/steps/step09-ops.md)
> 실습: [연습장(`node/practice`) step09](../../practice/README.md) (`outcomeOf` + `ALL_OUTCOMES`, 테스트 7개)

> 📌 노트 인용 — [전체 아키텍처](../../../../docs/notes/rag-support-assistant.md#전체-아키텍처)
>
> - `SupportAssistantService` 는 **문의 DB, 임베딩 API, pgvector, LLM API** 에 기댄다.
> - 문서 등록은 별도 작업이다 (등록이 안 돼 있어도 초안 API 자체는 떠 있다).
>
> → 기대는 곳이 셋(DB·임베딩·LLM)이니 헬스체크도 셋을 **실제로** 찔러 본다. "문서 0건" 은 등록 작업의 문제라 앱 장애(DOWN)로 보지 않는다.

새 용어 한 줄씩:

- **지표 (metric)** = 숫자로 세는 것 (요청 수, 걸린 시간). Prometheus 가 몇 초마다 `GET /metrics` 를 긁어 가서 시간별로 저장한다 (= Spring Actuator `/actuator/prometheus`).
- **카운터 / 히스토그램** = 늘기만 하는 숫자 / 시간을 칸(버킷)별로 센 것. 히스토그램으로 p95 (100건 중 95번째로 느린 값) 를 계산한다.
- **라벨** = 같은 지표를 나누는 꼬리표. `llm_requests_total{outcome="search_error"}` 의 `outcome`.
- **liveness / readiness** = "프로세스가 살아 있나" / "지금 요청을 받아도 되나". 실패했을 때 하는 일이 다르다 (재시작 / 트래픽만 빼기).
- **구조화 로그** = 사람이 읽는 문장 대신 필드가 있는 한 줄 (JSON). 로그 수집기(Loki, ELK)에서 `outcome="search_error"` 로 검색·집계할 수 있다.
- **멀티 스테이지 빌드** = Dockerfile 안에서 "빌드용 이미지" 와 "실행용 이미지" 를 나눈다. 컴파일러·테스트 도구는 실행 이미지에 안 들어간다.

## 왜

| 상황 (07·08 에서 겪은 것) | 이번 step 에서 |
| --- | --- |
| 07 카오스 훈련: 임베딩 서버를 내렸는데 **첫 오류에 알림이 안 울림** (`search_error` 시계열이 없다가 1 로 생겨서 `increase()` 가 0) | 앱 기동 때 모든 라벨을 **0 으로 미리 만든다** |
| 07 알림 규칙·Grafana 대시보드는 08 Python 앱의 지표 이름으로 짜여 있다 | 이름·라벨·버킷을 **글자까지 같게** → 규칙을 그대로 붙인다 |
| 08 `/health` 는 Ollama `/api/version` 만 봤다 → 모델을 안 받아 둬도 "ok" | `/v1/models` 목록에 **설정한 모델이 있는지** 본다 |
| step01~08 의 로그는 사람이 읽는 문장 + 문의 원문이 섞일 수 있음 | 요청마다 JSON 한 줄, **본문·PII 없음** |
| `npm run dev` 는 tsx 로 TS 를 바로 돌린다 (운영 서버에 TypeScript 를 깔아야 함) | 빌드 스테이지에서 번들 → 실행 이미지는 `node dist/server.js` |

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원 화면"] --> AR["assistantRouter<br/>POST /assistant/tickets/{id}/draft(/stream)"]
    AR --> S["AssistantService.observed()<br/>order → search → llm → guard"]
    S --> T[("ticket · order<br/>(DB)")]
    S --> R["Retriever<br/>임베딩 + pgvector"]
    S --> L{{"LlmClient"}}
    S -- "inc / observe" --> M["Metrics<br/>(prom-client Registry)"]
    S -- "JSON 한 줄" --> LOG["log.event"]
    OPS["opsRouter"] -- "GET /metrics" --> M
    OPS -- "GET /health/ready" --> H["HealthChecker<br/>db · llm · embedding 병렬"]
    H -. "SELECT count(*)" .-> T
    H -. "GET /v1/models" .-> L
    H -. "GET /v1/models" .-> R
    PROM["Prometheus<br/>(07 alerts.yml)"] -- "긁어 감" --> OPS
    DOCKER["Dockerfile<br/>HEALTHCHECK → /health/live"] --> OPS

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#fff3cd,stroke:#ffc107,color:#000
    class AR,T,R,L done
    class S,M,LOG,OPS,H,DOCKER todo
```

(노란색 = 이번 step 에서 만들거나 바꾼 것. Prometheus·Grafana 자체는 이 폴더 밖 — 메인 세션의 공용 설정)

### 모듈 구조

```mermaid
classDiagram
    direction LR
    class metrics_ts {
        +ALL_OUTCOMES ok·no_doc·needs_review·search_error·llm_error
        +STEPS order·search·llm
        +BUCKETS 0.5 … 300
        +outcomeOf(resultOrError) Outcome | null
        +createMetrics(opts) Metrics
    }
    class Metrics {
        registry: Registry
        requests: Counter~outcome~
        stepSeconds: Histogram~step~
        ttftSeconds: Histogram
        requestSeconds: Histogram
        tokens: Counter~kind~
        violations: Counter~rule~
    }
    class HealthChecker {
        +readiness() HealthReport
    }
    class opsRouter {
        GET /health/live
        GET /health/ready, /health
        GET /metrics
    }
    class AssistantService {
        +draft() / streamDraft()
        -observed(ticketId, mode, work)
        -generate(ctx, run, onToken) TTFT·토큰
        -record(...) 지표 + log.event
    }
    class DraftRun {
        mode · stage · steps · ttft
    }
    AssistantService --> Metrics
    AssistantService --> DraftRun
    AssistantService ..> metrics_ts : outcomeOf
    opsRouter --> Metrics
    opsRouter --> HealthChecker
    metrics_ts --> Metrics
```

`ops/` 는 `assistant/`·`rag/` 를 조금 안다 (예외 클래스·가드레일 규칙 이름). 반대로 `ticket/`·`order/` 는 여전히 아무것도 모른다.

## 흐름

```mermaid
sequenceDiagram
    participant C as 상담원 화면
    participant S as AssistantService
    participant M as Metrics
    participant L as log.event
    C->>S: POST /assistant/tickets/1/draft
    Note over S: run = {stage: order}
    S->>S: 문의·주문·orderFacts
    S->>M: support_step_seconds{step="order"}
    Note over S: stage = search
    S->>S: 검색 + 관련성 (임베딩 서버 다운이면 SearchUnavailableError)
    S->>M: support_step_seconds{step="search"}
    Note over S: stage = llm
    S->>S: streamOrOnce (첫 조각 → TTFT)
    S->>M: llm_ttft_seconds, support_step_seconds{step="llm"}, llm_tokens_total{kind}
    S->>S: 출력 가드레일
    S->>M: llm_requests_total{outcome=outcomeOf(결과)}, llm_request_seconds, guardrail_violations_total{rule}
    S->>L: {"event":"draft","outcome":"ok","steps":{...},"ttft":...}
    S-->>C: 200 DraftResponse
    Note over S: 예외면 outcomeOf(예외) → search_error / llm_error / null(404·400·끊김)<br/>로그에 stage + 예외 클래스명, 그리고 다시 throw → errorHandler 가 503/404
```

## 추가 / 변경한 파일

| 파일 | 무엇 |
| --- | --- |
| `src/ops/metrics.ts` | **새로.** 지표 6개 (08 과 같은 이름·라벨·버킷), `createMetrics()` = 앱마다 `new Registry()` + 라벨 0 초기화, `outcomeOf()`, `ALL_OUTCOMES` |
| `src/ops/health.ts` | **새로.** `HealthChecker.readiness()` — db(`count(*)`)·llm·embedding(`GET {base}/models`) 병렬, 각 3초 |
| `src/ops/opsRouter.ts` | **새로.** `/health/live`, `/health/ready`, `/health`(= ready), `/metrics` |
| `src/assistant/assistantService.ts` | `observed()` 로 draft·stream 을 감싸 지표·구조화 로그. 단계 시간 측정, **draft 도 내부는 `streamOrOnce`** (TTFT 를 재려고, = 08). 생성자 7번째 인자 `metrics` |
| `src/log.ts` | `log.event(level, fields)` — JSON 한 줄 |
| `src/app.ts` | 6번째 인자 `ops: { metrics?, health? }`, `opsRouter` 등록 |
| `src/server.ts` | `createMetrics({ defaultMetrics: true })` (Node 프로세스 지표 포함), `HealthChecker` 조립 |
| `src/config.ts` | `HEALTH_TIMEOUT_MS` (기본 3000) |
| `src/rag/sampleDocs.ts` | `SAMPLE_DOCS_DIR` 환경 변수 (이미지 안에서는 번들 때문에 상대 경로가 바뀜) |
| `package.json` | 의존성 `prom-client 15.1.3`, 스크립트 `build` (esbuild 번들) |
| `Dockerfile`, `.dockerignore` | **새로.** 멀티 스테이지, `node:20.20.1-bookworm-slim`, `npm ci`, non-root `node`, `HEALTHCHECK` = liveness |
| `test/ops.test.ts` | **새로.** 13개 — 라벨 0, outcome 5종 증가, 404·400 제외, 스트림, 레지스트리 분리, 헬스(모델 있음/없음/연결 거부/타임아웃), 로그에 본문·PII 없음 |

**의존성 추가: `prom-client`.** Prometheus 텍스트 형식(`# HELP`, `# TYPE`, `_bucket{le=...}`, `_sum`, `_count`)을 손으로 쓰는 것도 가능하지만, 히스토그램 누적 칸·라벨 이스케이프·동시성을 맞게 하려면 결국 같은 코드를 다시 짠다. Node 에서 사실상 표준이고 (Micrometer 자리), 의존성이 `tdigest`·`@opentelemetry/api` 정도로 작다. 기본 프로세스 지표(`process_resident_memory_bytes`, `nodejs_eventloop_lag_seconds`, GC)도 공짜로 얻는다.

## 핵심 포인트

> **step10 에서 바뀜 (2026-12-04) — readiness 의 503 은 db 만.** 상담원 화면을 붙여 부하(평균 700+)에서 돌려 보니 Ollama 목록 조회가 3초를 넘어 ready 가 503 인데, 앱은 그동안 초안을 정상으로 만들었다. LLM·임베딩은 **모든 인스턴스가 같이 쓰는** 외부 의존성이라, 이걸 readiness 에 걸면 LLM 하나가 흔들릴 때 모든 인스턴스가 트래픽에서 빠져 AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유). 그래서 지금은 llm·embedding 이 down 이면 **200 `UP` + `"degraded": ["llm"]`**, db 가 down 일 때만 503. 초안 요청은 여전히 개별로 503 + `stage` 로 실패하고, LLM 장애는 지표(`llm_error`)·알림과 `degraded` 로 본다. 아래 표·실측의 "503" 은 바꾸기 전(2026-12-03) 기록이다. → [step10](../../../frontend/README.md)
>
> **step10 후속 (2026-12-04 저녁) — DB 장애.** 기동 때 DB 가 없으면 세 언어 모두 12~17초 안에 종료(fail fast, 정상) → 09 compose 에 `restart: unless-stopped`. 운영 중 DB 가 죽으면 일반 요청은 이제 세 언어 모두 **503 + `stage: "db"`** (전에는 500). **Node 는 운영 중 DB 를 끄면 프로세스가 죽었다** (컨테이너 재시작 9 → 17): 놀던 커넥션의 `57P01` 이 `pg` 풀의 `'error'` 이벤트로 오는데 듣는 사람이 없어서. `createPool` 에 `pool.on('error')` 추가 (`test/dbPool.test.ts`), 판정은 `isDbUnavailable`. → [step10 후속 3](../../../frontend/README.md#3-db-장애--기동-때와-운영-중을-나눠-본다-컨테이너-실측)

### 1. 지표 이름을 08 과 글자까지 맞춘다 = 알림·대시보드 재사용

| 지표 | 종류 | 라벨 | 언제 |
| --- | --- | --- | --- |
| `llm_requests_total` | 카운터 | `outcome` = `ok` · `no_doc` · `needs_review` · `search_error` · `llm_error` | 초안 요청이 끝날 때 1 |
| `support_step_seconds` | 히스토그램 | `step` = `order` · `search` · `llm` | 단계가 **끝났을 때** (실패한 단계는 안 잼) |
| `llm_ttft_seconds` | 히스토그램 | | 첫 조각이 왔을 때 |
| `llm_request_seconds` | 히스토그램 | | 초안 요청 전체 (세는 outcome 일 때만) |
| `llm_tokens_total` | 카운터 | `kind` = `input` · `output` | LLM 응답을 받았을 때 (잘림·거절 422 도 토큰은 이미 씀) |
| `guardrail_violations_total` | 카운터 | `rule` = step08 6규칙 | 위반마다 |

버킷은 08 `BUCKETS` 그대로 `0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300` 초. prom-client 기본 버킷(0.005~10초)이면 자체 LLM 초안(20~35초)이 전부 `+Inf` 칸에 들어가 p95 가 의미 없어진다.

07 `alerts.yml` 의 `LlmErrors` 는 `increase(llm_requests_total{outcome=~"llm_error|search_error|mcp_error"}[2m]) > 0` 이다. 이름이 하나라도 다르면 (`llm_request_total`, `outcome="search_failed"`) 규칙은 **에러 없이 조용히** 아무것도 안 잡는다 — 그래서 "같게" 가 규칙이다. `mcp_error` 는 이 앱에서 생기지 않는다 (초안 흐름에서 MCP 를 부르지 않고, step05 는 MCP 를 **제공**만 한다). 규칙 쪽 정규식에 남아 있어도 해가 없다.

### 2. 라벨 0 초기화

```ts
for (const outcome of ALL_OUTCOMES) requests.labels(outcome).inc(0);   // prom-client: labels() 만으로는 시계열이 안 생긴다
for (const step of STEPS) stepSeconds.zero({ step });
```

Prometheus 의 `increase()` 는 **없던 시계열이 1 로 나타난 것**을 증가로 보지 않는다. 장애가 처음 나는 순간이 바로 그 순간이라, 미리 0 을 깔아 두지 않으면 첫 장애에 알림이 안 울린다 (07 카오스 훈련 사고, DESIGN "옮길 때 꼭 지킬 것" 6). 아래 실측에서 기동 직후 `llm_requests_total{outcome="search_error"} 0` 이 있고, 장애 한 번에 `1` 이 된다.

### 3. 레지스트리는 앱마다 (prom-client 전역 레지스트리 함정)

prom-client 는 `new Counter(...)` 를 하면 기본으로 **전역** `register` 에 붙는다 (= static 싱글턴). 테스트에서 `createApp()` 을 두 번 부르면 "A metric with the name llm_requests_total has already been registered" 로 터지거나, 숫자가 앞 테스트에서 이어진다. 그래서 `createMetrics()` 가 `new Registry()` 를 만들고 지표마다 `registers: [registry]` 로 붙인다. 테스트 "앱마다 레지스트리가 따로" 가 이걸 확인한다. (Spring 은 컨텍스트마다 `MeterRegistry` 빈이 따로라서 이 문제가 없다.)

### 4. liveness ≠ readiness

| | liveness `GET /health/live` | readiness `GET /health/ready` (`/health` 도 같음) |
| --- | --- | --- |
| 묻는 것 | 프로세스가 응답하나 | DB·LLM·임베딩이 지금 쓸 수 있나 |
| 보는 것 | 없음 (항상 `{"status":"UP"}`) | `count(*)`, `GET {base}/models` 에 설정 모델 |
| 실패하면 오케스트레이터가 | **재시작** | 트래픽만 뺀다 (재시작 안 함) |
| 누가 쓰나 | Docker `HEALTHCHECK`, k8s `livenessProbe` | k8s `readinessProbe`, 로드밸런서, 사람 |
| Spring 판 | `/actuator/health/liveness` | `/actuator/health/readiness` |

LLM 서버가 죽었다고 liveness 가 실패하면 앱이 재시작된다. 앱은 멀쩡하고 LLM 은 계속 죽어 있으니 **재시작 루프**만 돈다 (재시작하는 동안 LLM 이 필요 없는 문의 CRUD 까지 멈춘다). 그래서 Dockerfile `HEALTHCHECK` 는 liveness 로. 아래 장애 훈련에서 임베딩이 죽어 있는 동안에도 컨테이너는 `healthy` 였다.

판단 근거 몇 가지:

- **문서 0건은 UP** + `chunks=0` 경고. 초안은 `no_doc` 로 정상 응답하고, 앱을 내리거나 재시작해도 문서가 생기지 않는다 (등록 작업의 문제). 대신 07 `NoDocRateHigh` 알림이 잡는다.
- **모델 확인**: Ollama `/v1/models` 는 `bge-m3` 를 `bge-m3:latest` 로 보여 준다 → 설정값과 같거나 `:latest` 만 붙은 것을 같은 모델로 본다. vLLM 은 `--served-model-name` 그대로.
- **병렬 + 3초**: `Promise.allSettled` 로 셋을 동시에 → 가장 느린 것 하나만큼. 하나가 멈춰 있어도 3초면 `down: timeout`. 헬스체크가 오래 매달리면 오케스트레이터 쪽 타임아웃에 걸려 엉뚱하게 실패한다.
- 실패 사유는 짧게 (`down: ECONNREFUSED`, `down: model not loaded (qwen2.5:7b)`, `down: timeout`). 함정: `AbortSignal.timeout` 의 `DOMException` 은 `code` 가 **숫자 23** 이라 처음엔 `down: 23` 이 나왔다 → 이름(`TimeoutError`)을 먼저 본다.

### 5. 404·400 은 장애가 아니다

`outcomeOf()` 가 `null` 이면 `llm_requests_total`·`llm_request_seconds` 에 넣지 않는다.

| 경우 | outcome |
| --- | --- |
| 초안 작성, 위반·인젝션 없음 | `ok` |
| 초안 작성, 위반 또는 인젝션 의심 | `needs_review` |
| 근거 0건·관련성 문턱 미만 (LLM 안 부름, `model: ''`) | `no_doc` (인젝션 의심이어도) |
| `SearchUnavailableError` (임베딩 서버·검색 SQL) | `search_error` |
| `LlmUnavailableError` 503, `LlmServerError` 502, `AiResponseError` 422 (거절·잘림) | `llm_error` |
| 문의 없음 404, id 형식 400, 상담원이 스트림을 끊음, 모르는 예외 | 세지 않음 (로그에는 `not_found` / `cancelled` / `error`) |

오류율 알림 = `*_error / 전체`. 잘못된 id 를 많이 넣는 사람(또는 봇) 때문에 새벽에 알림이 울리면 안 된다. 사용자 오류는 HTTP 상태별 요청 수(다음 실습 과제)로 따로 본다.

**명세 밖으로 남긴 것**: 문의·주문 조회 DB 장애(`order` 단계)는 5개 outcome 어디에도 안 맞아 지금은 세지 않는다 (로그 `outcome: "error", stage: "order"`, HTTP 는 500 → step10 후속부터 연결 오류면 503 `stage: "db"`). 08 에서는 이 자리가 `mcp_error` 였다. DB 가 죽으면 readiness 가 `db: down` 이 되고, 검색도 같은 DB 라 다음 요청부터 대부분 `search_error` 로 잡힌다.

### 6. 구조화 로그: 본문 금지

```json
{"ts":"2026-12-03T12:43:21.720Z","level":"INFO","event":"draft","mode":"draft","ticket":1,"outcome":"needs_review","model":"qwen2.5:7b","inputTokens":1115,"outputTokens":113,"steps":{"order":0.005,"search":0.205,"llm":21.943},"ttft":6.745,"total":22.16,"needsReview":true,"violations":["placeholder"]}
{"ts":"2026-12-03T12:42:53.174Z","level":"ERROR","event":"draft","mode":"draft","ticket":1,"outcome":"search_error","model":"","inputTokens":0,"outputTokens":0,"steps":{"order":0.011},"ttft":null,"total":0.021,"needsReview":false,"violations":[],"stage":"search","error":"SearchUnavailableError"}
```

- 넣는 것: 문의 id, outcome, 모델, 토큰 수, 단계별 초, TTFT, `needsReview`, 위반 **규칙 이름만**, 장애면 `stage` + **예외 클래스명**.
- 넣지 않는 것: 문의 본문, 초안 본문, 위반 evidence (지어낸 전화번호일 수도 있다), 예외 메시지 (URL·본문 조각이 섞일 수 있다). 로그는 DB 보다 넓게 퍼진다 (수집기, 백업, 외주 운영자 화면).
- 장애 줄의 `steps` 를 보면 **어디까지 갔는지** 보인다 (`{"order":0.011}` + `stage: "search"` = 문의 조회는 됐고 검색에서 멈춤).
- 다른 INFO 줄도 확인했다 (`grep -rn 'log\.info' src`): 검색(`search roles=.. hits=..`), 관련성(`topSimilarity=..`), LLM(`model= in= out= ttftMs=`), 임베딩(`count= dims=`) 모두 숫자·이름만. Python 판에서는 검색 INFO 로그에 `query=` (가린 문의 본문)가 찍히던 것이 발견됐다 — Node 는 처음부터 검색어를 로그에 넣지 않았다. 본문이 나가는 줄은 `LOG_LLM_PROMPT=true` (step08, 기본 끔, 마스킹 확인용) 하나뿐이다. 이 로거에는 DEBUG 단계가 없어서 환경 변수 스위치로 대신한다.
- step08 의 `guardrail violation ... evidence=` 경고 줄은 그대로 두었다 (상담 품질 조사용. 운영에서는 이 줄의 보관 기간을 따로 정해야 한다 — 실습 과제).

### 7. draft 도 안에서는 스트리밍으로 받는다

TTFT(첫 토큰까지 시간)는 스트리밍으로 받아야 잴 수 있다. 08 Python 도 `/draft` 를 `stream=True` 로 받아서 잰다 → `draft()` 도 `streamOrOnce(..., onToken=무시)` 로 바꿨다. 응답 모양은 그대로. 스트리밍이 없는 `LlmClient` 구현체(테스트의 가짜)는 한 번에 받고 TTFT = 전체 시간이 된다. 바뀐 점: 타임아웃이 "전체 120초" 에서 "조각 사이 120초"(step02 의 스트리밍 규칙)로.

### 8. Docker: 번들해서 plain node 로

```
build  : node:20.20.1-bookworm-slim  npm ci (dev 포함) → tsc --noEmit → esbuild 번들 dist/server.js (84KB)
runtime: node:20.20.1-bookworm-slim  npm ci --omit=dev → dist/ + docs/ → USER node → node dist/server.js
```

- **왜 `tsc` 로 JS 를 안 뽑나**: 이 프로젝트는 `moduleResolution: Bundler` 라 import 에 `.js` 를 안 붙인다 (`from './ai'`). `tsc` 가 그대로 내보내면 Node ESM 은 `./ai` 를 못 찾는다. 그래서 타입 검사는 `tsc --noEmit`, 변환은 **esbuild** (tsx 가 이미 쓰는 것 — `npm ls esbuild` → `tsx > esbuild@0.28.2`, 새 의존성 아님). `--packages=external` 이라 express·pg 등은 번들에 안 넣고 `node_modules` 에서 읽는다.
- **번들 때문에 바뀐 것**: `sampleDocs.ts` 의 `new URL('../../docs/', import.meta.url)` 은 파일 위치 기준이다. 번들하면 `dist/server.js` 기준이 되어 엉뚱한 곳을 본다 → `SAMPLE_DOCS_DIR=/app/docs` 환경 변수.
- **non-root**: 공식 node 이미지에 이미 있는 `node`(uid 1000). `docker exec ... id` → `uid=1000(node)`.
- **태그 고정**: `node:20.20.1-bookworm-slim` (개발 PC 와 같은 Node). `node:20-slim` 처럼 쓰면 다음 빌드에 다른 Node 가 들어온다.
- **lock**: `npm ci` 는 `package-lock.json` 과 다르면 실패한다 (= 정확히 같은 버전). `npm install` 은 lock 을 고칠 수 있다.
- **HEALTHCHECK**: curl 을 설치하지 않고 Node 20 내장 `fetch` 로 `/health/live`.
- **설정은 환경 변수**: 컨테이너 안의 `localhost` 는 컨테이너 자신 → 호스트의 DB·Ollama 는 `host.docker.internal`.
- **빌드 컨텍스트 = 이 폴더** (`support-assistant/`). 08 처럼 저장소 루트를 쓸 필요가 없다 (앱이 다른 폴더를 안 읽는다).

## 실행 & 확인

```bash
cd 09-backend-integration/node/support-assistant
npm install
npm test                                   # vitest 112개 (LLM·DB 없이)

# 로컬 (tsx)
npm run dev
curl -s localhost:8091/health/live         # {"status":"UP"}
curl -s localhost:8091/health/ready        # {"status":"UP","checks":{"db":"ok (chunks=17)",...}}  (문서는 POST /documents/sample)
curl -s localhost:8091/metrics | grep -E '^llm_|^guardrail'

# Docker
docker build -t support-assistant-node:0.9 .
docker run -d --name node09-app -p 8091:8091 \
  -e DATABASE_URL=postgres://ai:ai@host.docker.internal:5433/ai_basic \
  -e LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
  -e EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1 \
  support-assistant-node:0.9
curl -s localhost:8091/health/ready
curl -s -X POST localhost:8091/assistant/tickets/2/draft
docker logs node09-app | grep '"event":"draft"'
docker inspect node09-app --format '{{.State.Health.Status}}'   # healthy
docker rm -f node09-app

# 장애 훈련: 임베딩 서버를 닫힌 포트로 (포트 1 같은 특수 포트 말고, 안 쓰는 높은 번호)
docker run -d --name node09-drill -p 8091:8091 ... -e EMBEDDING_BASE_URL=http://host.docker.internal:59173/v1 support-assistant-node:0.9
```

- `docker build` 가 `error getting credentials - err: exec: "docker-credential-desktop": executable file not found in $PATH` 로 멈추면: Docker Desktop 의 `Contents/Resources/bin` 이 PATH 에 없는 것. PATH 에 추가하거나, 공개 이미지만 받을 거면 `credsStore` 없는 `config.json` 을 둔 폴더를 `DOCKER_CONFIG` 로 지정한다 (이번 실측은 후자).

## 실제로 돌려본 결과 (2026-12-03)

환경: Node 20.20.1, Ollama `qwen2.5:7b` + `bge-m3` (다른 언어 앱 2개와 같은 Ollama 공유, PC 부하 높음), DB 조각 17개.

### 1. 테스트

- 완성본 `npx vitest run` **112개 통과** (step08 까지 99 + `ops.test.ts` 13), `npx tsc --noEmit` 통과.
- 연습장 step09: TODO 상태 **7/7 실패** → 정답 복사 **7/7 통과** → TODO 복원, `tsc --noEmit` 둘 다 통과.

### 2. `/metrics` 실제 출력 (발췌, 로컬 tsx, 초안 1건 뒤)

```
llm_requests_total{outcome="ok"} 1
llm_requests_total{outcome="no_doc"} 0
llm_requests_total{outcome="needs_review"} 0
llm_requests_total{outcome="search_error"} 0
llm_requests_total{outcome="llm_error"} 0
support_step_seconds_sum{step="order"} 0.01782774999999947
support_step_seconds_sum{step="search"} 0.4193550409999998
support_step_seconds_sum{step="llm"} 23.665502874999998
llm_ttft_seconds_bucket{le="10"} 0
llm_ttft_seconds_bucket{le="20"} 1
llm_ttft_seconds_sum 12.338201332999997
llm_ttft_seconds_count 1
llm_request_seconds_bucket{le="20"} 0
llm_request_seconds_bucket{le="30"} 1
llm_request_seconds_sum 24.106103083
llm_tokens_total{kind="input"} 1115
llm_tokens_total{kind="output"} 83
guardrail_violations_total{rule="password_request"} 0
... (6규칙 모두 0 으로 있음)
process_resident_memory_bytes 56655872
nodejs_version_info{version="v20.20.1",major="20",minor="20",patch="1"} 1
```

- 지표 종류(`# TYPE`) 33개 = 우리 것 6 + Node 기본 27.
- 시간의 97% 가 `llm` (23.7초 중 order 0.02 + search 0.42). TTFT 12.3초 — 부하가 높아서 첫 조각까지 오래 걸렸다 (프롬프트 1115 토큰을 먼저 읽어야 첫 글자가 나온다).
- 버킷 `le` 가 `0.5 … 300, +Inf` 로 08 과 같다.

### 3. 헬스 응답

```
GET /health/ready  200 {"status":"UP","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"}}
GET /health/live   200 {"status":"UP"}
```

`embedding: ok (bge-m3)` — Ollama 목록에는 `bge-m3:latest` 로 있다 (`:latest` 처리가 없으면 여기서 DOWN).

### 4. 장애 훈련 (Docker 컨테이너 하나, 재시작 없이)

임베딩 주소를 닫힌 포트 `host.docker.internal:59173` 로 띄운 뒤, 나중에 그 포트에 Ollama 로 넘기는 TCP 중계를 열어 "복구" 를 흉내 냈다.

| 순서 | 결과 |
| --- | --- |
| 1. 기동 직후 `/metrics` | `llm_requests_total{outcome="search_error"} 0` (라벨 0 초기화) |
| 2. `/health/ready` | **503** `{"status":"DOWN","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"down: ECONNREFUSED"}}` |
| 3. `/health/live` | **200** `{"status":"UP"}` — 컨테이너 상태도 계속 `healthy` (재시작 없음) |
| 4. 초안 | **503** `{"title":"Service Unavailable","detail":"문서 검색에 실패했습니다. ...","stage":"search"}` (0.02초) |
| 5. `/metrics` | `llm_requests_total{outcome="search_error"} 1` — **0 → 1**, `increase()` 가 잡는다 |
| 6. 중계 열기 → `/health/ready` | **200** `embedding: ok (bge-m3)` (앱은 그대로) |
| 7. 초안 | 200, 22.2초, TTFT 6.7초 |
| 8. `/metrics` | `needs_review 1`, `search_error 1`, `llm_ttft_seconds_count 1`, `llm_tokens_total{kind="input"} 1115`, `output 113`, `guardrail_violations_total{rule="placeholder"} 1` |

4번의 구조화 로그 `"steps":{"order":0.011},"stage":"search","error":"SearchUnavailableError"` 만 보고도 "문의 조회는 됐고 검색(임베딩)에서 멈춤" 이 보인다. 같은 시각 readiness 가 `embedding: down` → 07 런북 [05-db-search](../../../../07-llmops/runbook/05-db-search.md) 로 바로 간다.

7번 초안이 `needs_review` 가 된 이유: `[주문 1001]` 이 자리표시자 규칙에 걸렸다. 실제 주문 번호를 대괄호로 쓴 것이라 **오탐에 가깝다** (step08 "규칙의 한계"). 같은 초안에 "상품 수령일로부터 7일이 지나" (미출고 주문인데 수령일) 같은 사실 뒤집기도 있었지만 규칙은 못 잡는다 — 지표는 "규칙이 잡은 것" 만 센다.

### 5. Docker 이미지

| 항목 | 값 |
| --- | --- |
| 이미지 | `support-assistant-node:0.9` |
| 빌드 방식 | **멀티 스테이지** (이미지 안에서 `npm ci` → `tsc --noEmit` → esbuild). 베이스 이미지를 받아 둔 뒤 빌드 26초 |
| 크기 | `docker images` **356MB** (베이스 `node:20.20.1-bookworm-slim` 312MB + 실행 의존성 `npm ci --omit=dev` 37.9MB + dist 98KB + docs 29KB), 압축 전송 크기(`docker image inspect .Size`) 76.6MB |
| 실행 사용자 | `uid=1000(node)` |
| 확인 | `/health/ready` 200, `/metrics` 200, 초안(문의 2) 200 34.5초 (TTFT 20.2초, 토큰 922/103, 위반 없음), `HEALTHCHECK` → `healthy` |
| 메모리 | `process_resident_memory_bytes` 86MB (초안 1건 뒤) |

참고: 같은 PC 의 08 Python 이미지(`python:3.12-slim` + 전체 lock)와 비교하면 Node 실행 의존성은 38MB 로 작다. 대부분은 베이스 이미지(Node 런타임 + Debian)다. 더 줄이려면 `node:20-alpine`(musl, ~130MB) 이나 distroless — 대신 디버깅 도구가 없어진다.

## 실습 과제

1. **07 알림 규칙 붙이기**: `07-llmops/monitoring/prometheus.yml` 에 `job_name: support-ai-node`, target `host.docker.internal:8091` 을 추가하고 `alerts.yml` 을 그대로 읽게 한다. `LlmErrors` 의 `up{job="support-ai"}` 부분만 job 이름을 맞추면 된다. 임베딩을 닫힌 포트로 바꿔 `LlmErrors` 가 Firing 되는지 본다.
2. **모델 교체 때 볼 지표**: `LOCAL_LLM_MODEL` 을 다른 모델로 바꾸기 전후로 `llm_ttft_seconds`·`llm_request_seconds` p95, `llm_tokens_total{kind="output"}` / 요청 수 (답이 길어졌나), `guardrail_violations_total{rule="foreign_script"}` (중국어 섞임), `outcome="needs_review"` 비율을 비교한다. readiness 가 `model not loaded` 를 내는지도 (모델을 안 받아 둔 채로 바꿔 보기).
3. **HTTP 상태별 요청 수**: `http_requests_total{route, status}` 카운터를 Express 미들웨어로 (`res.on('finish')`). 404·400 은 여기서 본다. 주의: 라벨에 `req.originalUrl` 을 그대로 넣으면 `/tickets/1`, `/tickets/2` … 마다 시계열이 생긴다 (카디널리티 폭발) → `req.route.path` 로.
4. **order 단계 장애를 어떻게 셀까**: DB 를 닫힌 포트로 바꾸면 지금은 500 + 세지 않음이다. `outcome="db_error"` 를 새로 만들지, `search_error` 에 넣을지 정하고 이유를 쓴다 (07 규칙·대시보드에 미치는 영향 포함).
5. **evidence 로그 보관**: step08 의 `guardrail violation ... evidence=` 줄에는 LLM 이 지어낸 번호가 들어갈 수 있다. 이 줄을 운영 로그에서 빼거나 보관 기간을 짧게 하는 방법을 적어 본다.

## 다음

→ 09 마무리: [세 언어 비교](../../../README.md) (같은 step 을 Spring·Node·Python 으로 — 지표 이름이 같으니 한 대시보드에 세 앱을 나란히), 그리고 상담원 화면(프론트) 연동 — 스트리밍 `done` 이벤트의 `needsReview`·`sources` 를 화면에 붙이기.

→ **step10 상담원 화면** (세 언어 공용 하나): [frontend/README.md](../../../frontend/README.md) — nginx 프록시 뒤에서 이 앱의 `/health/ready`·스트림·`done` 을 화면에 붙였다.
