# Step 09. 운영 — 지표 · 헬스체크 · 구조화 로그 · Docker (07 을 이 앱에)

> 목표: 앱이 **"지금 괜찮은가, 어디가 느린가, 무엇이 고장났나"** 를 스스로 말하게 한다. 08 Python 과 **글자까지 같은 이름**의 Prometheus 지표, 의존성을 실제로 찔러 보는 readiness 와 그것과 분리한 liveness, 본문 없는 구조화 로그 한 줄, 그리고 Docker 이미지.
> 선행: [step08](step08-eval-guardrail.md) (가드레일 → 위반 규칙), Python [07 LLMOps](../../../../07-llmops/README.md) (Prometheus·Grafana·알림·카오스 훈련), [08 통합 서비스](../../../../08-integration/README.md) (`support_service.py` 지표 정의, `main.py` `/health`, `Dockerfile`), [08 DESIGN.md](../../../../08-integration/DESIGN.md#옮길-때-꼭-지킬-것-지금까지-실제로-난-사고) (지표·헬스체크·이미지 행, 5·6)
> 실습: [연습장 step09](../../practice/README.md) (`DraftOutcomes` — 결과 → 라벨, 테스트 7개)

> 📌 노트 인용 — [결론](../../../../docs/notes/rag-support-assistant.md#결론)
>
> - 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
>
> → 이 세 단계(검색 · LLM · 반환)가 그대로 지표의 `step` 라벨과 장애 구분(`search_error` / `llm_error`)이 된다. 운영자는 "초안이 안 나온다" 가 아니라 **"검색 단계에서 임베딩 서버 연결 거부"** 를 봐야 한다.

새 용어 한 줄 정리

- **Actuator**: Spring Boot 의 운영용 엔드포인트 모음 (`/actuator/health`, `/actuator/prometheus` …). Spring 에 붙이는 "관리자 창구".
- **Micrometer**: 지표 API. SLF4J 가 로그의 파사드이듯 지표의 파사드 — 코드는 Micrometer 만 알고, 내보내는 형식(Prometheus 등)은 registry(드라이버)가 정한다.
- **Prometheus 형식**: `이름{라벨="값"} 숫자` 줄로 된 텍스트. Prometheus 서버가 주기적으로 긁어 간다(scrape).
- **히스토그램 버킷 (`le`)**: "이 시간 이하로 끝난 요청이 몇 개" 의 누적 개수. p95 같은 분위수를 서버에서 계산하는 재료.
- **liveness / readiness**: "프로세스가 살아 있나" (아니면 재시작) / "지금 요청을 받아도 되나" (아니면 트래픽만 뺌).
- **구조화 로그**: 사람이 읽는 문장 대신 기계가 읽는 필드(JSON) 한 줄. 로그 수집기에서 `outcome="search_error"` 처럼 검색한다.

## 왜

| 문제 | 어디서 봤나 | step09 에서 |
| --- | --- | --- |
| 지표 이름이 앱마다 다르면 07 의 `alerts.yml`·대시보드를 앱마다 다시 써야 한다 | 07 · 08 | 08 Python 과 **글자까지 같은 이름·라벨·버킷** |
| 라벨이 첫 오류 때 처음 생기면 `increase()` 가 0 → **첫 장애에 알림이 안 울렸다** | 07 카오스 훈련 (DESIGN 6) | 기동 시 모든 라벨 0 으로 미리 생성 |
| 08 `/health` 는 Ollama `/api/version` 만 봐서, **모델이 안 받아져 있어도 UP** | 08 | `GET /v1/models` 에 설정 모델이 있는지 |
| LLM 이 죽었을 때 헬스체크 실패 → 컨테이너 재시작 → 그래도 LLM 은 죽어 있음 → **재시작 루프** | 운영 일반 | liveness(프로세스만) ≠ readiness(의존성) |
| step07·08 의 INFO 로그에 `query="…"` (가린 문의 본문)이 찍혔다 | step07~08 | INFO 에서 빼고 DEBUG 로. 구조화 로그에는 본문·PII 없음 |

## 설계도

### 전체 중 이번 step 의 위치

```mermaid
flowchart LR
    UI["상담원<br/>POST .../draft (/stream)"] --> AS["AssistantService<br/>step01~08"]
    AS -- "DraftTrace<br/>단계별 시간·TTFT·토큰" --> DM["DraftMonitor<br/>step09"]
    DM --> AM["AssistantMetrics<br/>Micrometer step09"]
    DM --> LOG["draft_result {JSON}<br/>구조화 로그 step09"]
    AM --> PROM["/actuator/prometheus<br/>step09"]
    HC["/health, /health/ready, /health/live<br/>/actuator/health/{liveness,readiness}<br/>step09"] --> DH["DependencyHealth<br/>db · llm · embedding 병렬"]
    DH -.-> DB[("PostgreSQL<br/>document_chunk")]
    DH -.-> LLM["GET {llm}/models"]
    DH -.-> EMB["GET {embedding}/models"]
    P["Prometheus<br/>(07 alerts.yml)"] -. scrape .-> PROM
    D["Docker 이미지<br/>HEALTHCHECK = liveness"] -.-> HC

    classDef done fill:#d4edda,stroke:#28a745,color:#000
    classDef todo fill:#eeeeee,stroke:#999999,color:#666,stroke-dasharray: 4 3
    class UI,AS,DM,AM,LOG,PROM,HC,DH,DB,LLM,EMB,D done
    class P todo
```

Prometheus·Grafana 를 띄우는 공용 compose 는 메인 세션에서 따로 만든다 (회색). 이 step 은 앱이 **긁어 갈 수 있게 내놓는 것**까지.

### 클래스 구조

```mermaid
classDiagram
    direction LR
    class AssistantService {
        +draft(ticketId, role)
        +streamDraft(ticketId, role, onToken)
        -observed(trace, body)
    }
    class DraftTrace {
        <<요청마다 새로>>
        +next(stage)
        +end()
        +firstToken()
        +llmResult(result)
        steps · ttft · stage
    }
    class DraftMonitor {
        <<Component>>
        +record(trace, result, error)
        ~logLine() String
    }
    class DraftOutcomes {
        <<순수 함수>>
        ALL_OUTCOMES
        +outcomeOf(result, error) String
    }
    class AssistantMetrics {
        <<Component>>
        BUCKETS · STEPS
        +outcome() +step() +ttft()
        +request() +tokens() +violation()
    }
    class DependencyHealth {
        +check() Report
        ~checkModel() ~checkDb()
    }
    class HealthController {
        GET /health/live
        GET /health · /health/ready
    }
    class HealthConfig {
        <<Configuration>>
        dependencyHealth
        dependenciesHealthIndicator
    }
    AssistantService --> DraftTrace
    AssistantService --> DraftMonitor
    DraftMonitor --> DraftOutcomes
    DraftMonitor --> AssistantMetrics
    AssistantMetrics --> DraftOutcomes : ALL_OUTCOMES 0 초기화
    AssistantMetrics --> OutputGuardrails : RULES 0 초기화
    HealthController --> DependencyHealth
    HealthConfig --> DependencyHealth
```

## 흐름

```mermaid
sequenceDiagram
    participant C as AssistantController
    participant S as AssistantService
    participant T as DraftTrace
    participant M as DraftMonitor
    participant R as AssistantMetrics
    C->>S: draft / streamDraft
    S->>T: new (stage=order)
    Note over S: 1 문의 · 가드레일 입력 · 주문 · 사실
    S->>T: next("search")
    Note over S: 질문 임베딩 · 관련성 문턱 · 하이브리드 검색
    alt 근거 없음
        S->>T: end()
    else 근거 있음
        S->>T: next("llm")
        Note over S: LLM (스트림이면 첫 조각에 T.firstToken())
        S->>T: llmResult · end()
    end
    alt 성공
        S->>M: record(trace, result, null)
    else 예외 (검색 실패, LLM 실패, 404 …)
        S->>M: record(trace, null, e) 후 예외 그대로 다시 던짐
    end
    M->>M: outcome = DraftOutcomes.outcomeOf(result, e)
    M->>R: outcome · 요청 시간 (null=404 면 건너뜀) · 단계 시간 · TTFT · 토큰 · 위반 규칙
    M->>M: log draft_result {JSON 한 줄}
```

예외는 다시 던지므로 HTTP 상태(503 `stage: search` 등)와 SSE `error` 이벤트는 step08 과 같다.

## 추가 / 변경한 파일

| 파일 | 역할 | Python 대응 (08) |
| --- | --- | --- |
| `ops/DraftOutcomes` | 결과/예외 → `ok`·`no_doc`·`needs_review`·`search_error`·`llm_error`, 404·400 은 `null`(안 셈). `ALL_OUTCOMES` | `REQUESTS.labels(...)` 분기 |
| `ops/AssistantMetrics` | Micrometer Counter·Timer 6종, **생성자에서 모든 라벨 0**, SLO 버킷 10개 | `Counter`, `Histogram`, `BUCKETS`, `for _outcome in ...` |
| `ops/DraftTrace` | 요청 하나의 단계별 시간·TTFT·토큰·마지막 단계 | `timings`, `mark()` |
| `ops/DraftMonitor` | 끝날 때 지표 + 구조화 로그 한 줄 (`draft_result {...}`) | `finally:` 블록 |
| `ops/health/DependencyHealth` | db·llm·embedding 병렬 검사, 타임아웃 3초, 모델 목록 확인 | `main.py` `/health` (개선) |
| `ops/health/HealthController` | `/health`, `/health/ready`, `/health/live` (Node·Python 과 같은 경로·JSON) | `/health` |
| `ops/health/HealthConfig` | `DependencyHealth` Bean + Actuator `dependencies` HealthIndicator | |
| `assistant/AssistantService` | `observed()` 로 감싸기, `trace.next()`, 스트림 TTFT. INFO 로그에서 검색어·evidence 제거(DEBUG 로) | |
| `assistant/guardrail/OutputGuardrails` | `RULES` 상수 (6규칙 이름, 0 초기화용) | |
| `application.yml` | `management.*` (노출 `health,prometheus`, probes, liveness·readiness 그룹), `ops.health.timeout` | |
| `build.gradle` | `spring-boot-starter-actuator`, `micrometer-registry-prometheus` | `prometheus_client` |
| `Dockerfile`, `Dockerfile.jar`, `.dockerignore` | 멀티 스테이지 / 호스트 jar 단일 스테이지 | `08-integration/Dockerfile` |
| `test/.../ops/...` | 지표 3 · outcome 3 · 로그 2 · 헬스 6 · 헬스 API 2, `AssistantServiceTest` +7 | |

**의존성 추가 2개** (명세 허용 범위):

- `spring-boot-starter-actuator` — 헬스 그룹(liveness/readiness)과 `/actuator/prometheus` 엔드포인트, Micrometer 자동 설정. 직접 만들면 `MeterRegistry` 수명·HTTP 지표·JVM 지표를 다 손으로 해야 한다.
- `io.micrometer:micrometer-registry-prometheus` — Micrometer 지표를 Prometheus 텍스트로 내보내는 "드라이버". 없으면 `/actuator/prometheus` 가 안 생긴다.
- 버전은 Boot BOM 이 정한다 (실제: Micrometer 1.18.0, Prometheus client 1.10.0).

## 핵심 포인트

> **step10 에서 바뀜 (2026-12-04) — readiness 의 503 은 db 만.** 상담원 화면을 붙여 부하(평균 700+)에서 돌려 보니 Ollama 목록 조회가 3초를 넘어 ready 가 503 인데, 앱은 그동안 초안을 정상으로 만들었다. LLM·임베딩은 **모든 인스턴스가 같이 쓰는** 외부 의존성이라, 이걸 readiness 에 걸면 LLM 하나가 흔들릴 때 모든 인스턴스가 트래픽에서 빠져 AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유). 그래서 지금은 llm·embedding 이 down 이면 **200 `UP` + `"degraded": ["llm"]`**, db 가 down 일 때만 503. 초안 요청은 여전히 개별로 503 + `stage` 로 실패하고, LLM 장애는 지표(`llm_error`)·알림과 `degraded` 로 본다. 아래 표·실측의 "503" 은 바꾸기 전(2026-12-03) 기록이다. → [step10](../../../frontend/README.md)
>
> **step10 후속 (2026-12-04 저녁) — DB 장애.** 기동 때 DB 가 없으면 세 언어 모두 12~17초 안에 종료(fail fast, 정상) → 09 compose 에 `restart: unless-stopped`. 운영 중 DB 가 죽으면 일반 요청은 이제 세 언어 모두 **503 + `stage: "db"`** (전에는 500). Spring 은 Hikari `connection-timeout` 기본 30초 때문에 DB 장애 중 요청이 **36초** 만에 500 으로 끝났다 → 5초로 줄임 (`application.yml`), 핸들러는 `GlobalExceptionHandler.handleDbUnavailable`. → [step10 후속 3](../../../frontend/README.md#3-db-장애--기동-때와-운영-중을-나눠-본다-컨테이너-실측)

### 1. 지표 이름을 08 과 글자까지 맞추는 이유 = 알림·대시보드 재사용

07 의 `alerts.yml` 은 `increase(llm_requests_total{outcome=~"llm_error|search_error|mcp_error"}[2m]) > 0`, `histogram_quantile(0.95, … llm_request_seconds_bucket …)` 처럼 **이름으로** 지표를 찾는다. Spring 앱이 `llm_request_count` 처럼 조금만 달라도 알림이 조용히 안 울린다 (에러가 안 나고 그냥 "데이터 없음").

Micrometer 는 이름을 `.` 으로 쓰고 Prometheus registry 가 바꾼다. 실제 `/actuator/prometheus` 출력으로 확인한 대응:

| Micrometer (코드) | Prometheus (출력) | 08 Python |
| --- | --- | --- |
| `Counter "llm.requests" tag outcome` | `llm_requests_total{outcome="…"}` | 같음 |
| `Counter "llm.tokens" tag kind` | `llm_tokens_total{kind="input"\|"output"}` | 같음 |
| `Counter "guardrail.violations" tag rule` | `guardrail_violations_total{rule="…"}` | 같음 |
| `Timer "support.step" tag step` | `support_step_seconds_bucket{step,le}` `_count` `_sum` | 같음 (+ `_max`) |
| `Timer "llm.ttft"` / `"llm.request"` | `llm_ttft_seconds_*` / `llm_request_seconds_*` | 같음 (+ `_max`) |

- `_total` 은 Counter 에 registry 가 붙이고, `_seconds` 는 Timer 의 기본 단위(초)에서 온다. 그래서 코드에는 `llm.requests` 라고 쓴다 (`llm.requests.total` 로 쓰면 `_total_total` 이 될 수 있다).
- **버킷**: Timer 는 기본으로 히스토그램을 안 내보낸다. `publishPercentileHistogram()` 을 켜면 Micrometer 기본 버킷 수십 개가 나와 08 과 달라진다 → 끄고 `serviceLevelObjectives(0.5s, 1s, …, 300s)` 로 **정확히 10개 + `+Inf`**. 출력의 `le` 는 `"0.5"`, `"1.0"`, `"2.0"` … `"300.0"` (Python `prometheus_client` 도 `1.0` 형식이라 같다).
- Micrometer Timer 는 `*_seconds_max` 게이지를 하나 더 낸다. 08 에는 없지만 이름이 달라 기존 알림에 영향이 없다.
- `mcp_error` 는 없다: 이 앱은 주문을 MCP 가 아니라 같은 앱의 `OrderService` 로 직접 조회한다 (step04 워크플로). 07 알림식의 `mcp_error` 는 매칭 0 이라 무해하다.
- 경로 차이: Python·Node 는 `/metrics`, Spring 은 **`/actuator/prometheus`**. Prometheus 의 scrape 설정에서 `metrics_path: /actuator/prometheus` 한 줄로 맞춘다. 지표 이름이 같으니 알림·대시보드는 그대로.
- 공통 태그(`application="support-assistant"`)는 일부러 안 붙였다. 앱 구분은 Prometheus 의 `job`·`instance` 라벨로.

### 2. 라벨 0 초기화 (DESIGN 6)

`AssistantMetrics` 생성자가 `ALL_OUTCOMES` 5개, `OutputGuardrails.RULES` 6개, `TOKEN_KINDS` 2개, `STEPS` 3개를 **기동 시 모두 등록**한다. 기동 직후 출력에 `llm_requests_total{outcome="search_error"} 0.0` 이 있어야 첫 장애에서 `increase()` 가 0 → 1 을 잡는다 (아래 실측). 새 규칙을 `checkOutput` 에 추가하면 `RULES` 에도 넣어야 한다 — 연습장 step09 의 "outcomeOf 가 내는 값은 전부 ALL_OUTCOMES 안에" 테스트가 같은 생각.

### 3. liveness ≠ readiness

| | liveness | readiness |
| --- | --- | --- |
| 묻는 것 | 프로세스가 요청을 받을 수 있나 | 지금 초안을 만들 수 있나 |
| 보는 것 | 아무 의존성도 안 봄 | db(조각 수) · llm(모델 목록) · embedding(모델 목록), 병렬 3초 |
| 경로 (세 언어 공통) | `GET /health/live` | `GET /health/ready` (= `GET /health`) |
| 경로 (Spring 표준) | `/actuator/health/liveness` (`livenessState`) | `/actuator/health/readiness` (`readinessState` + `dependencies`) |
| 실패하면 | 오케스트레이터가 **재시작** | **트래픽만 뺌**, 앱은 살려 둠 |
| Docker `HEALTHCHECK` | ✅ 이것 | ❌ (LLM 장애 = 컨테이너 unhealthy → 재시작 루프) |

- 문서 0건(`chunks=0`)은 **UP + 경고**. 초안은 `no_doc` 으로 답하고, 문의 목록 같은 기존 기능은 멀쩡하다. DOWN 으로 하면 "문서 등록 전" 이라는 이유로 앱 전체가 트래픽을 못 받는다 (기능 저하 ≠ 장애). 대신 07 의 `NoDocRateHigh` 알림이 잡는다.
- 모델 이름: Ollama 는 태그 없이 받은 모델을 `bge-m3:latest` 로 보여 준다 → 설정 `bge-m3` 와 같은 것으로 본다 (`hasModel`). 이걸 안 하면 멀쩡한 서버가 DOWN 으로 보인다.
- 응답에는 예외 **클래스 이름만** (`down: ConnectException`). 메시지에는 내부 주소·접속 문자열이 섞일 수 있다. JDK HttpClient 의 연결 거부는 `ConnectException ← ClosedChannelException` 이라 맨 안쪽 원인까지 파면 오히려 못 알아본다 (테스트에서 발견해서 고침).
- Actuator 는 `health,prometheus` 만 노출했다 (`/actuator/env` 404 확인). `show-details: always` 는 연습용 — 운영에서는 `when-authorized`.
- `/mcp` (step05 MCP 서버)는 Actuator 와 경로가 안 겹친다. `initialize` 호출로 그대로 동작 확인.

### 4. 404·400 은 장애가 아니다

`DraftOutcomes.outcomeOf` 가 `NotFoundException`(없는 문의)·`BadRequestException`(역할 헤더)에 `null` 을 주면 `DraftMonitor` 는 `llm_requests_total`·`llm_request_seconds` 에 넣지 않는다. 누가 없는 번호로 계속 부르면 오류율 알림이 울리는 일을 막는다. 사용자 오류는 Spring 이 자동으로 내는 `http_server_requests_seconds_count{status="404"}` 로 따로 본다. 분류 안 되는 예외(스트림 중 화면을 닫음 등)도 `null` — 로그에는 `"outcome":"not_counted"` 로 남는다.

### 5. 구조화 로그: 한 줄에 필드만, 본문은 없다

```json
draft_result {"event":"draft","ticket":1,"stream":false,"outcome":"ok","model":"qwen2.5:7b","inputTokens":1086,"outputTokens":107,"steps":{"order":0.13,"search":0.24,"llm":28.05,"total":28.47},"ttft":null,"needsReview":false,"violations":[]}
draft_result {"event":"draft","ticket":1,"stream":false,"outcome":"search_error",…,"steps":{"order":0.24,"total":0.28},…,"stage":"search","error":"SearchUnavailableException","cause":"EmbeddingUnavailableException"}
```

- 넣지 않는 것: 문의 본문, 초안 본문, 위반 `evidence`(초안 일부), 검색어(문의로 만든다), 예외 메시지. 로그는 보관이 길고 보는 사람이 많다. `DraftMonitorTest` 가 전화번호·본문이 없는지 고정한다.
- 같은 이유로 step07·08 의 INFO 로그 `draft context … query="…"`, `draft not_found … query=`, `guardrail violation … evidence=` 를 **INFO 에서 빼고 DEBUG** 로 옮겼다. 확인이 필요할 때만 `logging.level.com.example.assistant=DEBUG`.
- TTFT 는 **스트림에서만** 잰다. `POST /draft` 는 한 번에 받는 호출(`generate`)이라 첫 토큰 시점이 없다 (`"ttft":null`). 08 Python 은 초안을 항상 스트리밍으로 받아서 매번 쟀다 — 차이를 기록해 둔다.
- 메시지 앞에 Logback 기본 접두사(시각·레벨)가 붙는다. 줄 전체를 JSON 으로 하려면 Boot 의 `logging.structured.format.console: ecs` (실습 과제).

### 6. Docker: 멀티 스테이지, non-root, 태그 고정, HEALTHCHECK=liveness

- 빌드 컨텍스트 = 이 폴더 (저장소 루트 파일을 안 쓴다).
- 1단계 `eclipse-temurin:21.0.13.1_2-jdk-noble` 에서 `build.gradle` 먼저 복사 → 의존성 다운로드 레이어 → `src/main` 복사 → `bootJar`. 2단계 `eclipse-temurin:21.0.13.1_2-jre-alpine` 에 jar 만 (JDK·Gradle·소스 없음).
- `adduser -S app` + `USER app` (root 금지). `HEALTHCHECK` 는 `wget …/health/live` (alpine 에는 curl 이 없고 busybox wget 이 있다).
- 설정은 환경변수: `SPRING_DATASOURCE_URL`, `LOCAL_LLM_BASE_URL`, `EMBEDDING_BASE_URL` 기본값이 `host.docker.internal`. 컨테이너 안의 `localhost` 는 컨테이너 자신이다.
- 의존성 "lock": `build.gradle` 에 동적 버전이 없고 Boot BOM 이 나머지를 고정한다 → 같은 `build.gradle` 이면 같은 jar (npm `ci` · `requirements.lock.txt` 자리). 더 엄격히는 Gradle dependency locking (실습 과제).
- 대안 `Dockerfile.jar`: 호스트에서 `./gradlew bootJar` 한 jar 를 복사만 하는 단일 스테이지. **이번에 실제로 쓴 쪽은 이것** (아래 실측 5).
- `.dockerignore`: `build/` 를 빼되 `!build/libs/support-assistant-0.0.1-SNAPSHOT.jar` 만 다시 넣는다 (컨텍스트 126MB = jar 하나). `.env`·`eval/reports/` 도 뺀다.

## 실행 & 확인

```bash
cd 09-backend-integration/spring/support-assistant
./gradlew bootRun          # 또는 ./gradlew bootJar && java -jar build/libs/support-assistant-0.0.1-SNAPSHOT.jar

# 지표 (기동 직후 0 줄 확인)
curl -s localhost:8090/actuator/prometheus | grep -E '^(llm_|support_step|guardrail_)'

# 헬스
curl -s localhost:8090/health/ready      # {"status":"UP","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"}}
curl -s localhost:8090/health/live       # {"status":"UP"}
curl -s localhost:8090/actuator/health/readiness

# 초안 → 지표·로그
curl -s -X POST localhost:8090/assistant/tickets/1/draft
curl -s -N -X POST localhost:8090/assistant/tickets/1/draft/stream     # TTFT 는 스트림에서
grep draft_result <앱 로그>

# 장애 훈련: 임베딩 서버를 닫힌 포트로
EMBEDDING_BASE_URL=http://127.0.0.1:<닫힌 포트>/v1 java -jar build/libs/support-assistant-0.0.1-SNAPSHOT.jar

# Docker (멀티 스테이지)
docker build -t support-assistant-spring:step09 .
#   또는 호스트 jar: ./gradlew bootJar && docker build -f Dockerfile.jar -t support-assistant-spring:step09 .
docker run --rm -p 8090:8090 --add-host=host.docker.internal:host-gateway support-assistant-spring:step09
```

## 실제로 돌려본 결과 (2026-12-03)

환경: qwen2.5:7b + bge-m3 (Ollama, Node·Python 실습과 같이 씀), PC 부하 높음 (load average 50~180). 앱은 `bootJar` + `java -jar` 로 띄웠다.

**테스트**: `./gradlew test` 108개 통과 (step09 추가 23개: 지표 3 · outcome 3 · 로그 2 · 헬스 6 · 헬스 API 2 · 초안 흐름 +7). 연습장 step09: TODO 상태 7/7 실패 → 정답 7/7 통과 → TODO 복원.

### 1) 기동 직후 `/actuator/prometheus` (발췌, 실제 바이트)

```
# HELP llm_requests_total 초안 요청 결과
# TYPE llm_requests_total counter
llm_requests_total{outcome="llm_error"} 0.0
llm_requests_total{outcome="needs_review"} 0.0
llm_requests_total{outcome="no_doc"} 0.0
llm_requests_total{outcome="ok"} 0.0
llm_requests_total{outcome="search_error"} 0.0
llm_tokens_total{kind="input"} 0.0
llm_tokens_total{kind="output"} 0.0
guardrail_violations_total{rule="claimed_action"} 0.0
…(6규칙 모두 0.0)
# TYPE llm_ttft_seconds histogram
llm_ttft_seconds_bucket{le="0.5"} 0
llm_ttft_seconds_bucket{le="1.0"} 0
llm_ttft_seconds_bucket{le="2.0"} 0
llm_ttft_seconds_bucket{le="5.0"} 0
llm_ttft_seconds_bucket{le="10.0"} 0
llm_ttft_seconds_bucket{le="20.0"} 0
llm_ttft_seconds_bucket{le="30.0"} 0
llm_ttft_seconds_bucket{le="60.0"} 0
llm_ttft_seconds_bucket{le="120.0"} 0
llm_ttft_seconds_bucket{le="300.0"} 0
llm_ttft_seconds_bucket{le="+Inf"} 0
llm_ttft_seconds_count 0
llm_ttft_seconds_sum 0.0
support_step_seconds_bucket{step="search",le="0.5"} 0
…
```

Content-Type `text/plain;version=0.0.4;charset=utf-8`. 버킷은 08 과 같은 10개 + `+Inf` (기본 버킷 안 섞임).

### 2) 헬스

```
GET /health/ready                → 200 {"status":"UP","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"}}
GET /health/live                 → 200 {"status":"UP"}
GET /actuator/health/liveness    → 200 {"components":{"livenessState":{"status":"UP"}},"status":"UP"}
GET /actuator/health/readiness   → 200 {"components":{"dependencies":{"details":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"},"status":"UP"},"readinessState":{"status":"UP"}},"status":"UP"}
```

Ollama 목록에는 `bge-m3:latest` 로 나오지만 `ok (bge-m3)` — 이름 비교가 `:latest` 를 같은 것으로 본다.

### 3) 정상 초안 → 지표

| 요청 | 결과 | 로그 `steps` (초) | 지표 변화 |
| --- | --- | --- | --- |
| `POST /tickets/99999/draft` | 404 | `{"total":0.07}`, `"outcome":"not_counted"` | **변화 없음** (사용자 오류) |
| `POST /tickets/1/draft` + `X-User-Role: boss` | 400 | (서비스까지 안 옴) | 변화 없음 |
| `POST /tickets/1/draft` | 200, 28.5s | order 0.13 · search 0.24 · **llm 28.05** | `ok` 1, 토큰 in 1086 / out 107, `ttft_count` 0 |
| `POST /tickets/2/draft/stream` | 200 | order 0.02 · search 0.23 · llm 15.23, **ttft 5.17** | `ok` 2, `llm_ttft_seconds_bucket{le="10.0"} 1` |

시간의 거의 전부가 LLM 단계다 — 07 에서 본 것과 같다 (검색·DB 는 1초 미만).

### 4) 장애 훈련 (07 카오스 훈련 축소판) — 같은 프로세스 안에서 다운 → 복구

임베딩 base-url 을 비어 있는 포트(58212)로 두고 앱을 띄웠다. 복구는 그 포트에 Ollama 로 가는 TCP 중계(스크래치 스크립트)를 켜서 — **앱을 재시작하지 않고** 카운터가 이어지게.

| 시점 | 확인 | 결과 |
| --- | --- | --- |
| 다운 | `/health/ready` | **503** `{"status":"DOWN","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"down: ConnectException"}}` |
| 다운 | `/health/live`, `/actuator/health/liveness` | **200** (재시작 대상 아님) |
| 다운 | `/actuator/health/readiness` | 503, `dependencies` DOWN |
| 다운 | `POST /draft` | **503** `{"detail":"문서 검색을 할 수 없습니다…","stage":"search"}` |
| 다운 | `POST /draft/stream` | `event:error` `{"message":"…","stage":"search"}` |
| 다운 | `llm_requests_total{outcome="search_error"}` | **0.0 → 2.0** (draft + stream). 라벨이 미리 있었으니 `increase()` 가 잡는다 |
| 다운 | 로그 | `"outcome":"search_error","steps":{"order":0.24,"total":0.28},"stage":"search","error":"SearchUnavailableException","cause":"EmbeddingUnavailableException"` |
| 복구 (중계 켬) | `/health/ready` | 200, `embedding: ok (bge-m3)` |
| 복구 | 스트림 초안 1건 | `ok` 0 → **1**, `llm_ttft_seconds_count` 0 → **1** (ttft 15.98s), `llm_tokens_total{kind="input"}` 0 → **1086**, output 0 → 91 |

### 5) Docker

**실제로 쓴 것: `Dockerfile.jar` (호스트 bootJar 복사, 단일 스테이지) + 레거시 빌더 `DOCKER_BUILDKIT=0`.** 멀티 스테이지 `Dockerfile` 은 작성만 하고 이번엔 빌드를 끝내지 못했다:

- BuildKit 이 로컬에 이미 받아 둔 베이스 이미지(`eclipse-temurin:21.0.13.1_2-jdk-noble`, `-jre-alpine`)의 레지스트리 메타데이터를 `resolve` 하는 데 **매번 500~570초** 걸렸고 캐시도 안 됐다 (부하 + 자격 증명 도우미 문제로 추정. 처음엔 `# syntax=docker/dockerfile:1` 줄이 프런트엔드 이미지를 받으려다 `docker-credential-desktop` 을 못 찾아 바로 실패 → 그 줄은 지웠다. 기본 내장 프런트엔드도 `RUN --mount=type=cache` 를 지원한다).
- 레거시 빌더는 로컬 이미지를 그대로 써서 **14초**에 끝났다. 단 `RUN --mount` 는 BuildKit 전용이라 멀티 스테이지 `Dockerfile` 은 레거시 빌더로 못 돌린다 → 부하가 낮을 때 `docker build -t support-assistant-spring:step09 .` 로 다시 확인할 것 (못 한 일).

> **2026-12-04 멀티 스테이지 완주 (step10 후속).** 메타데이터 500초의 원인은 부하가 아니라 **자격 증명 도우미**였다: 빈 설정 폴더(`DOCKER_CONFIG=<{} 만 든 폴더>`)로 BuildKit 을 돌리니 메타데이터 조회 **0.1초**. 부하 평균 43~54 에서:
>
> | 빌드 | 걸린 시간 | 내역 |
> | --- | --- | --- |
> | 처음 | **292s** | 의존성 다운로드 층 88s, `bootJar` 175s, 내보내기 18s |
> | 소스 한 줄만 바꿈 | 351s | 의존성 층 **CACHED** (88s 절약). `bootJar` 가 341s — 이미지 안에는 이전 `build/` 가 없어 매번 전체 컴파일 + 부하 변동 |
> | 바뀐 것 없음 | 7s | 모든 층 캐시 |
>
> 결과 이미지 534MB (Dockerfile.jar 판 535MB 와 같음), `uid=100(app)`, 이미지 안에 `javac`·`gradle` 없음, HEALTHCHECK `healthy`, 진짜 DB 로 ready UP (`chunks=17`). → 09 compose 를 **멀티 스테이지로 되돌렸다**. `Dockerfile.jar` 는 `build/libs` 의 jar 를 그대로 복사하므로 `bootJar` 를 깜빡하면 **옛 코드가 경고 없이** 이미지에 들어간다 (재현성 > 속도). 빠른 반복이 필요할 때만 `Dockerfile.jar`.

| 항목 | 결과 |
| --- | --- |
| 이미지 | `support-assistant-spring:step09` — `docker images` **535MB** (풀린 크기), `docker image inspect .Size` 189.9MB (압축). 베이스 jre-alpine 295MB / 76MB, jar 레이어 126MB |
| 사용자 | `docker exec … id` → `uid=100(app) gid=101(app)` (root 아님) |
| 기동 | 5.3초 (`JAVA_TOOL_OPTIONS: -XX:MaxRAMPercentage=75` 적용 확인) |
| `GET /health/ready` | 200 `{"status":"UP","checks":{"db":"ok (chunks=17)","llm":"ok (qwen2.5:7b)","embedding":"ok (bge-m3)"}}` — `host.docker.internal` 로 호스트 DB·Ollama |
| `GET /health/live` | 200, Docker `HEALTHCHECK` 상태 `healthy` |
| `GET /actuator/prometheus` | 200 |
| 초안 1건 (`POST /tickets/2/draft`) | 200, 54.0s, **`needs_review`** — 초안 중간에 중국어 + `[公司名称]`, `[日期]` (step07·08 의 7B 중국어 전환이 그대로) |
| 지표 | `llm_requests_total{outcome="needs_review"} 1.0`, `guardrail_violations_total{rule="foreign_script"} 1.0`, `{rule="placeholder"} 2.0`, `llm_tokens_total{kind="input"} 893.0` |
| 로그 | `draft_result {"ticket":2,"outcome":"needs_review",…,"steps":{"order":0.04,"search":4.28,"llm":49.59,"total":53.93},…,"violations":["foreign_script","placeholder","placeholder"]}` (본문 없음) |

컨테이너는 확인 후 지웠다 (`docker rm -f`). 이미지는 남겨 둠.

참고: 위반 카운터는 **위반 건수**라 같은 규칙이 한 초안에서 두 번 걸리면 2 가 오른다 (08 Python 과 같음). "위반이 있었던 초안 수" 는 `llm_requests_total{outcome="needs_review"}` 로 본다.

## 실습 과제

- [ ] 연습장 step09: `DraftOutcomes` (`./gradlew test --tests "*step09*"` 초록 7개)
- [ ] 07 의 `monitoring/alerts.yml` 을 이 앱에 붙이기: Prometheus scrape 설정에 `metrics_path: /actuator/prometheus`, 포트 8090. 임베딩을 닫힌 포트로 두고 `LlmErrors` 알림이 2분 안에 firing 되는지 (라벨 0 초기화를 지우면 어떻게 되는지도)
- [ ] 모델 교체 (`LOCAL_LLM_MODEL=qwen2.5:14b` 등) 때 볼 지표 표 만들기: `llm_request_seconds` p95, `llm_ttft_seconds` p50, `llm_tokens_total` 증가율, `guardrail_violations_total{rule="foreign_script"}`, `llm_requests_total{outcome="needs_review"}` 비율 — step08 `evalRun` 통과 비율과 같이
- [ ] `POST /draft` 도 TTFT 를 재도록 바꿔 보기 (08 처럼 내부적으로 스트림 호출). 무엇이 달라지나 (Claude 비교용 구현체의 기본 `stream`)
- [ ] `logging.structured.format.console: ecs` 로 앱 전체 로그를 JSON 으로. `draft_result` 를 메시지 문자열 대신 필드로 (SLF4J `addKeyValue`)
- [ ] Gradle dependency locking (`dependencyLocking { lockAllConfigurations() }` → `./gradlew dependencies --write-locks` 로 `gradle.lockfile` 생성) 을 켜고 커밋 — 이후 버전이 바뀌면 빌드가 실패한다
- [ ] `/actuator/health` 를 `show-details: when-authorized` 로 바꾸고, readiness 결과를 몇 초 캐시하기 (probe 가 1초마다 오면 LLM 서버에 `/models` 가 1초마다 간다)

## 다음

→ 09 마무리: 세 언어(Spring · Node · Python) 비교 — 같은 지표 이름·헬스 JSON·평가셋으로 나란히 돌려 보기, 그리고 상담원 화면(프론트) 연동. Redis 캐시는 아직 하지 않았다 (README 표).

→ **step10 상담원 화면** (세 언어 공용 하나): [frontend/README.md](../../../frontend/README.md) — nginx 프록시 뒤에서 이 앱의 `/health/ready`·스트림·`done` 을 화면에 붙였다.
