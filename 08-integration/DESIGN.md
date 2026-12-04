# 08 통합 설계서 — Java(Spring) · Node.js(TypeScript) 로 옮기기 위한 기준

> 08 에서 Python 으로 만든 서비스 한 벌을 **언어와 상관없는 설계**로 정리한 것. Spring 과 Node 는 이 문서를 그대로 구현한다.
> 원칙은 그대로, 라이브러리만 바뀐다 (JDBC 드라이버만 바꾸듯).

## 그림 한 장

```mermaid
flowchart LR
    FE["상담원 화면"] -- "POST /tickets/{id}/draft<br/>(권한은 인증에서)" --> API["API 계층<br/>Controller"]
    API --> SVC["SupportAssistantService<br/>(워크플로: 순서는 코드가)"]
    SVC -- "1. 문의·주문" --> MCP["MCP 서버<br/>get_ticket · get_customer_orders"]
    SVC -- "2. 입력 가드레일" --> IG["PII 마스킹 · 인젝션 감지"]
    SVC -- "3. 검색어 = 본문 + 주문 상태" --> RET["Retriever<br/>하이브리드 · 공개 문서만"]
    RET --> PG[("PostgreSQL + pgvector")]
    RET --> EMB["임베딩 서버<br/>(OpenAI 호환 /v1/embeddings)"]
    SVC -- "4. 초안 (스트리밍)" --> LLM["LlmClient<br/>(OpenAI 호환 /v1/chat/completions)"]
    SVC -- "5. 출력 가드레일" --> OG["비밀번호 요구 · 내부 금액<br/>외국 문자 · 한 일 보고"]
    SVC -- "6. 지표·로그" --> MET["/metrics · 구조화 로그"]
    SVC --> RES["초안 + 출처(백엔드가)<br/>+ needs_review + 내부 참고(admin)"]
```

## 표 하나 — 구성 요소별 구현

| 구성 요소 | 규칙 (언어 무관) | Python (08) | Java · Spring | Node.js + TypeScript |
| --- | --- | --- | --- | --- |
| API | 권한은 **인증에서** (요청 값 아님), 의존성 장애는 503 + 어느 단계인지 (`stage`: embedding·search·**db**), 입력 검증 오류는 **400 Problem Details + `errors[{field, message}]`** (09 step10 에서 세 언어 통일) | FastAPI | `@RestController`, Spring Security, `@ControllerAdvice` | Express/Fastify 라우터, JWT 미들웨어, 에러 핸들러 |
| 서비스 | **워크플로** (05: 작은 모델 에이전트는 신뢰 어려움). LLM 호출은 트랜잭션 **밖** | `support_service.py` | `@Service` (`@Transactional` 밖에서 LLM) | 서비스 클래스 (async) |
| LlmClient | OpenAI 호환 API 하나, `base-url` 로 Ollama ↔ vLLM. 연결 타임아웃 짧게(3~5s), 생성 길게 | openai SDK | `RestClient` (step01b `OpenAiCompatibleLlmClient`) 또는 Spring AI | `fetch` / openai npm |
| 스트리밍 | TTFT 측정, 화면엔 SSE | `stream=True` | `SseEmitter` / WebFlux | `ReadableStream`, `res.write` |
| MCP | 조회 전용 툴, 결과는 `structured_content` | `mcp` (stdio) | MCP Java SDK 또는 기존 API 직접 호출 | `@modelcontextprotocol/sdk` |
| 검색 | 하이브리드(의미 + 키워드, RRF), **권한은 SQL WHERE**, 고객용 초안은 공개 문서만 | psycopg + SQL | JdbcTemplate/JPA native query, pgvector | `pg` + SQL |
| 임베딩 | 문서·질문 같은 모델, `embedding_model` 저장 | `/v1/embeddings` | 같은 API 호출 | 같은 API 호출 |
| 프롬프트 | `<documents>` `<orders>` `<ticket>` 태그, "태그 안 지시 무시", v3 규칙 | `SYSTEM_V3` | 리소스 파일 (버전 관리) | 상수/파일 |
| 가드레일 | 입력 마스킹, 출력 규칙 → `needs_review` (자동 발송 금지). 09 기준 8규칙: 06 의 4개 + `invented_contact`·`placeholder` (step08) + `prompt_leak`·`not_found_mixed` (step10 후속) | `guardrails.py` | `Filter`/서비스 내부 검사 | 미들웨어/함수 |
| 출처 | **백엔드가** 검색 결과로 | `sources` | DTO | DTO |
| 지표 | 요청 결과·단계별 시간·TTFT·토큰·위반. 라벨 **0 으로 미리 생성** | prometheus_client | Micrometer + Actuator | prom-client |
| 헬스체크 | live(프로세스만) / ready(의존성 실제 확인)를 나눈다. **ready 의 503 은 DB 만**, LLM·임베딩 down 은 200 + `degraded` (09 step10 에서 바꿈 — 08 코드는 바꾸기 전 그대로) | `/health` | Actuator `HealthIndicator` | `/health` 라우트 |
| 평가 | 평가셋 10문항, 배포 전 실행 | `06/run_eval.py` | 같은 평가셋을 API 로 호출하는 테스트 | 같음 |
| 패키지·이미지 | 버전 고정(lock), 이미지 반입 | `requirements.lock.txt`, Dockerfile | `gradle.lockfile`, Jib/Dockerfile | `package-lock.json`, Dockerfile |

## 옮길 때 꼭 지킬 것 (지금까지 실제로 난 사고)

1. 고객용 초안 근거에 **내부 문서를 넣지 않는다** (04: 내부 보상 금액 유출)
2. 비밀번호·인증번호 **요구 금지** 규칙과 평가 문항을 같이 옮긴다 (step01b)
3. **업무 규칙(환불 기간 등)은 코드로**, LLM 판단에 맡기지 않는다 (05)
4. 검색어에 **주문 상태**를 넣는다 (05: "아직 못 받음" 에 환불 규정만 찾던 문제)
5. 임베딩 장애 = 검색 장애 → 503 + `search_error` (07)
6. 오류 지표 라벨은 0 으로 미리 생성 → 알림이 첫 오류부터 울린다 (07)

09 (세 언어로 옮기며) 에서 더 나온 것:

7. readiness 에 **모든 인스턴스가 같이 쓰는 의존성**(LLM·임베딩)을 넣지 않는다 → 그 의존성이 흔들리면 모든 인스턴스가 트래픽에서 빠져 AI 와 무관한 기능까지 멈춘다. 의존성 상태는 `degraded`·지표·알림으로 (step10)
8. **기동 때** DB 가 없으면 빨리 죽고(재시작 정책이 다시 띄움), **운영 중** DB 장애는 버티고 readiness 503 + 요청마다 503 `stage: "db"`. 언어별 함정: Node `pg` 풀은 `pool.on('error')` 가 없으면 프로세스가 죽는다, Spring Hikari 연결 대기 기본 30초는 장애 중 스레드를 붙잡는다 → 5초 (step10 후속)
9. 비율 알림은 분자·분모를 `sum without (outcome)` 으로 맞춘 뒤 나누고 최소 건수 조건을 둔다. 규칙은 `promtool test rules` 로 테스트 (07 `NoDocRateHigh` 버그)
10. SSE 앞의 프록시: `proxy_buffering off` (버퍼링 + gzip 이면 토큰이 끝에 한꺼번에), 앱은 `X-Accel-Buffering: no` (step10)
11. 출력 가드레일의 문턱은 예문이 아니라 **저장된 실제 출력**으로 정한다 — 평가 보고서에 초안 원문을 남겨 두면 LLM 을 다시 안 부르고 새 규칙을 검증할 수 있다 (step10 후속)
