# 09. 백엔드 연동 — 같은 설계를 언어별로 (Spring · Node · Python)

> 목표: [08 통합](../08-integration/README.md) 에서 Python 으로 확인한 서비스 한 벌을 **실무 언어로 옮긴다**. 설계는 하나([DESIGN.md](../08-integration/DESIGN.md)), 언어만 바꾼다 — JDBC 드라이버만 바꾸듯.
> 이 저장소는 **학습용**이다. 언어마다 "완성본 + 연습장" 을 같은 step 번호로 맞춘다.

## 구조

```
09-backend-integration/
├── spring/                         Java 21 · Spring Boot 4
│   ├── support-assistant/          완성본 (기존 문의 서비스에 AI 를 step 별로 붙임)
│   └── practice/                   연습장: step 별 TODO + JUnit 채점, 정답 solutions/
├── node/                           Node.js + TypeScript (NestJS 아님)
│   ├── support-assistant/          완성본
│   └── practice/                   연습장: TODO + 테스트 채점
├── python/                         Python · FastAPI (01~08 은 주제별 예제, 여기는 같은 서비스를 step 별로)
│   ├── support-assistant/          완성본
│   └── practice/                   연습장: TODO + pytest 채점
├── frontend/                       step10: 상담원 화면 하나 (세 백엔드 공용, 빌드 도구 없음) + nginx 프록시 + 연습장(SSE 파서)
├── docker-compose.yml              step09: 세 앱 + Prometheus + Grafana 한 번에 (+ step10 web :8093)
└── monitoring/prometheus.yml       세 앱을 job=support-ai 로 수집 (07 알림 그대로), 언어는 lang 라벨
```

```mermaid
flowchart LR
    D["08 DESIGN.md<br/>(언어 무관 설계)"] --> SP["spring/"]
    D --> ND["node/"]
    D --> PY["python/"]
    SP --> FE["frontend/ (상담원 화면, step10)"]
    ND --> FE
    PY --> FE
```

## step 번호 (세 언어 공통)

| step | 붙이는 기능 | Spring | Node | Python |
| --- | --- | --- | --- | --- |
| 00 | 기존 서비스: 문의 CRUD (AI 없음) | ✅ | ✅ | ✅ |
| 01 | LLM 답변 초안 + LLM 교체 구조 (자체 LLM 기본) | ✅ (01, 01b) | ✅ | ✅ |
| 02 | 초안 스트리밍 (SSE, TTFT) | ✅ | ✅ | ✅ |
| 03 | 문의 자동 분류 (JSON 스키마 구조화 출력 → 검증 → 저장) | ✅ | ✅ | ✅ |
| 04 | 주문 조회를 붙인 정확한 초안 (워크플로, **업무 규칙은 코드**) | ✅ | ✅ | ✅ |
| 05 | MCP (문의·주문 조회 툴) | ✅ | ✅ | ✅ |
| 06 | 문서 등록 (청킹, 임베딩, pgvector) | ✅ | ✅ | ✅ |
| 07 | 문서 검색 기반 초안 + 출처 (권한 필터, 출처는 백엔드가) | ✅ | ✅ | ✅ |
| 08 | 평가·가드레일 (06 평가셋을 API 로) | ✅ | ✅ | ✅ |
| 09 | 운영 (지표·헬스체크·구조화 로그·Docker) | ✅ | ✅ | ✅ |
| 10 | 상담원 화면 + nginx 프록시 (세 언어 공용 **하나**) → [frontend/](frontend/README.md) | ✅ | ✅ | ✅ |
| 다음 | Redis: 검색어 임베딩 캐시 + 초안 중복 생성 잠금 (초안·검색 결과는 캐시 안 함) → [cache-design.md](cache-design.md) | 📘 | 📘 | 📘 |

- 각 언어 폴더의 README 에 상세 진행 상황.
- 공통 원칙 6가지 (내부 문서는 초안 근거에서 제외, 비밀번호 요구 금지, 업무 규칙은 코드로, 검색어에 주문 상태, 임베딩 장애 = 503, 지표 라벨 0 초기화) → [DESIGN.md](../08-integration/DESIGN.md#옮길-때-꼭-지킬-것-지금까지-실제로-난-사고)

## 세 앱을 한 번에 띄우기 (step09)

```bash
docker compose up -d --wait                                   # 저장소 루트: DB (:5433)
ollama serve                                                  # Mac: qwen2.5:7b, bge-m3
(cd 09-backend-integration/spring/support-assistant && ./gradlew bootJar)   # Spring 이미지는 호스트 jar 를 복사
docker compose -f 09-backend-integration/docker-compose.yml up -d --build
```

| 확인 | 주소 |
| --- | --- |
| 준비 상태 (DB·LLM·임베딩 실제 확인) | `localhost:8090/health/ready`, `:8091/health/ready`, `:8092/health/ready` |
| 지표 | Spring `:8090/actuator/prometheus`, Node `:8091/metrics`, Python `:8092/metrics` |
| Prometheus (07 알림 규칙 그대로) | http://localhost:9092 |
| Grafana (07 대시보드 그대로) | http://localhost:3002 |
| 상담원 화면 (step10, 백엔드 고르기) | http://localhost:8093 |

실제로 돌려본 결과 (2026-12-03): 세 앱 모두 `UP` (`db: ok (chunks=17)`, `llm: ok (qwen2.5:7b)`, `embedding: ok (bge-m3)`), Prometheus 타깃 3개 `up`, 세 앱 모두 `llm_requests_total{outcome="search_error"}` 가 기동 직후 0 으로 존재, 07 알림 규칙 5개 로드. **Node 컨테이너를 멈추자 약 40초 뒤 `SupportAiDown{lang="node"}` 가 firing** (규칙 `for: 30s`) → 지표 이름을 08 과 글자까지 맞춘 덕에 07 알림을 고치지 않고 세 언어에 그대로 썼다.

| 언어 | 바로 가기 |
| --- | --- |
| Spring | [완성본](spring/support-assistant/README.md) · [연습장](spring/practice/README.md) |
| Node.js + TypeScript | [node/](node/README.md) · [완성본](node/support-assistant/) · [연습장](node/practice/README.md) |
| Python (FastAPI) | [python/](python/README.md) · [완성본](python/support-assistant/) · [연습장](python/practice/README.md) |

## 세 언어로 만들면서 찾은 것 (2026-12-03)

| 발견 | 어디서 | 내용 |
| --- | --- | --- |
| SSE 앞 공백 — **내 오판** | Python 작업 중 의심 → 내가 바이트코드를 잘못 읽고 Spring 에 "수정" 추가 | 실제 응답을 브라우저 규칙으로 이어 붙이자 모든 조각 사이에 공백이 생김 → Spring 7.1 은 원래 `data: `(공백 포함)로 쓴다. 수정을 되돌림. **추측 말고 실제 바이트를 본다** |
| **Node fetch 는 헤더를 최대 300초만 기다린다** | Node | 내장 `fetch`(undici) 의 `headersTimeout` 기본 300초를 못 바꿈 → 비스트리밍 생성이 5분을 못 넘음 (설정을 600초로 해도 315초에 실패). undici `Agent` 로 연결 5초 / 응답 대기 = 설정값 분리 |
| **Spring AI MCP 기본 통신 방식이 문서와 다름** | Spring step05 | 메타데이터 기본값은 streamable 인데 실제로는 예전 SSE 로 떠서 클라이언트가 404 → `protocol: STREAMABLE` 명시 |
| **시간 초과가 "연결 실패" 로 찍힘** | Spring step04 실측 | 서버는 살아 있고 부하로 느렸는데 로그는 "연결 실패" → 운영자가 잘못된 runbook 으로 감. 원인별 메시지로 분리 |
| **UTC 로 저장된 시각** | Python | DB `now()` 가 UTC → 9시간 차이. 앱에서 시각을 넘기도록 |
| **pg 가 DATE 를 하루 전으로 보여 줌** | Node step04 | `pg` 는 DATE 컬럼을 로컬 자정의 `Date` 객체로 바꾸고, JSON 으로 내보낼 때 UTC 로 바뀌어 하루 전 날짜가 됨 → 경과일 계산이 하루 틀어짐. DATE 는 문자열 그대로 받도록 type parser 지정 |
| **코드가 계산한 사실을 LLM 이 뒤집기도 한다** | Node step04 실측 | 주문 1002 사실은 "하자 환불 기간(30일)도 지남" 인데 초안이 "하자 시 환불 가능" 이라고 씀. 같은 프롬프트로 Spring·Python 실행에서는 맞게 씀 → 실행마다 흔들린다. 줄어들 뿐 0 이 아니므로 **step08 평가·가드레일**로 잡는다 |
| **툴 예외 메시지 전달이 언어마다 다름** | Python step05 | Spring AI 는 예외 메시지를 그대로 클라이언트에 전달, Python SDK 는 일반 예외 메시지를 숨기고 `ToolError` 만 전달 → "찾을 수 없음" 같은 안내는 `ToolError` 로 |
| **Python MCP 를 `mount` 로 붙이면 307 리다이렉트** | Python step05 | `app.mount("/mcp")` 는 `POST /mcp` → `/mcp/` 307. SDK 는 따라가지만 왕복이 늘고 다른 클라이언트는 실패할 수 있음 → 라우트를 FastAPI 라우터에 직접 붙이고 session manager 는 lifespan 에서 시작 |
| **fetch 는 포트 1 에 연결을 시도하지 않는다** | Node step06 | "서버 다운" 흉내로 `127.0.0.1:1` 을 썼더니 fetch 표준의 막힌 포트라 `bad port` 로 실패 → 테스트는 통과했지만 원인이 달랐다. 빈 포트를 열었다 닫아서 진짜 연결 거부(ECONNREFUSED)로. step01 LLM 클라이언트 테스트도 같은 문제라 고침 |
| **청킹 결과가 세 언어 글자까지 같다** | step06 | 4문서 17조각, Python 04 `chunker.py` 결과와 비교해 동일. 같은 질문의 검색 top3 거리도 세 언어 같음 (0.3545 / 0.3827 / 0.4542) |
| **권한 필터 없이 검색하면 내부 문서가 섞인다** | Python step06 확인 | "환불은 언제 들어오나요?" top3 에 admin 전용 "보상 및 예외 처리 기준 (내부)" → step07 은 권한을 **검색 SQL** 에 |
| 재등록하면 문서 id 가 바뀐다 | Node step06 | 삭제 후 삽입이라서. 출처는 id 말고 `source_uri`·제목으로 보여 준다 (step07) |
| **문서를 넣으니 근거는 좋아졌지만 사실 뒤집기는 늘었다** | step07 실측 (세 언어) | ✅ "비밀번호 찾기" 안내 생김, 지어낸 연락처 사라짐, 내부 문서는 고객 초안에 0건. ⚠️ 입력이 3~4배(약 1,100 토큰)가 되자 7B 가 코드가 계산한 주문 사실을 반대로 쓰거나 1002 를 빠뜨림, Spring 실행 3번 중 2번 **중국어가 섞임** → step08 (출력 언어 검사, 주문 사실 평가, 여러 번 돌려서 비율로) |
| **한국어 키워드 검색은 문장 질문에 0건** | step07 (세 언어) | PostgreSQL `'simple'` 은 조사를 못 뗀다 ("환불은" ≠ "환불") → 하이브리드인데 사실상 의미 검색만. 주문 상태 힌트(맨 명사)는 키워드에도 걸린다. 개선은 형태소 분석기(운영 과제) |
| 검색 0건일 때 `model` 값이 언어마다 다름 | step07 → step08 수정 | Node·Python `""`, Spring `null` → step08 에서 Spring 도 `""`. Spring `SseEmitter` 180초 고정도 임베딩+생성 타임아웃+60초로 |
| **평가: 06 과 같은 10문항인데 6~7/10** (06 Python v3 는 10/10) | step08 (세 언어, 1번씩) | 실패 대부분이 **중국어 섞임**과 새 규칙 `placeholder`. 문의 1(주문 사실)은 3번 돌리면 0~2번 통과 → **한 번 결과로 판단하면 안 된다**는 걸 숫자로 확인 |
| **채점 통과 ≠ 맞는 답** | Spring·Node step08 | 문의 1 초안이 사실을 뒤집었는데 `must_not` 표현만 피해서 통과 → 세 언어 평가셋에 "취소는 어렵"·"취소가 어렵" 추가. 문구 채점의 한계 (LLM 채점기 06 `judge.py` 를 붙이는 게 다음 단계) |
| **system 프롬프트가 고객 초안으로 샘** | Node step08 실측 | 7B 가 system 프롬프트 전체를 (중국어로) 출력. 이번엔 다른 규칙에 걸렸지만 한국어로 새면 못 잡는다 → `prompt_leak` 규칙 필요 → **step10 후속에서 세 언어 추가** |
| **규칙이 못 잡는 것 / 잘못 잡는 것** | step08 (세 언어) | 못 잡음: 라틴 문자 섞임("잠gas 됩니다"), 미래형 약속("취소해드리도록 하겠습니다"), 번호 없는 "고객센터로 문의". 잘못 잡음: `password_request` 가 "알려주지 않으셔도"·"입력해 주셨는지" 에 걸림 (06 정규식 그대로라 세 언어 같이 고칠 것) |
| **관련성 문턱 0.55 의 한계** | step08 (세 언어) | 주식 질문(0.33)은 걸렀지만 "다른 쇼핑몰은 배송 며칠?"(0.67)은 주제가 같아 통과 → 우리 규정으로 답함. 정상 문항 최저 0.577 이라 문턱을 올리기도 어렵다 |
| 정규식 경계가 언어마다 다름 | Node·Spring step08 | JS `\b`·`\d` 는 ASCII 기준, Java 는 `UNICODE_CHARACTER_CLASS` 로 Python 에 맞춤 → "010…로" 처럼 번호 뒤에 조사가 붙으면 결과가 언어마다 다를 수 있다 (테스트로 고정, 문서에 표) |
| **운영 지표 이름을 맞추니 알림을 그대로 재사용** | step09 (세 언어) | Spring 은 Micrometer 이름(`llm.requests`)이 `llm_requests_total` 로 바뀌는 걸 실제 출력으로 확인, 버킷은 `serviceLevelObjectives` 로 08 과 같게. 한 Prometheus·한 알림 규칙으로 세 앱 |
| **헬스체크가 정상 서버를 DOWN 으로** 볼 뻔 | Python step09 | Ollama 는 모델을 `bge-m3:latest` 로 보여 준다 → 이름 비교에 `:latest` 허용 (세 언어) |
| **운영 로그에 문의 본문이 찍히고 있었다** | Python·Spring step09 | 검색 로그의 `query=`(가린 본문), 가드레일 `evidence=`(초안 일부)가 INFO → DEBUG 로. 구조화 로그에는 본문·PII 없음 (테스트로 고정) |
| Python 로그 형식이 안 먹던 원인 | Python step09 | MCP SDK 가 먼저 `logging.basicConfig` 를 불러서 앱 설정이 무시됨 → `force=True` |
| alive ≠ ready | step09 (세 언어) | 임베딩 다운 때 ready 503·live 200 → 컨테이너는 재시작되지 않고 복구 후 그대로 정상. LLM 이 죽었다고 앱을 재시작하면 재시작 루프 |
| Docker 빌드가 안 끝남 | Spring·Node step09 | `docker-credential-desktop` 이 PATH 에 없어 BuildKit 이 멈추거나 실패, 부하로 메타데이터 조회 500초+ → Spring 은 호스트 jar 복사(`Dockerfile.jar`), 멀티 스테이지는 부하 낮을 때 다시 |
| 이미지 크기 | step09 | Python 287MB (08 의 479MB → 앱 전용 requirements), Node 356MB (베이스 312MB), Spring 535MB (jar 126MB) |
| 같은 프롬프트 = 같은 입력 토큰 | 세 언어 | 문의 1 초안 입력 173 토큰, 분류 결과도 세 언어 동일 (REFUND/HIGH, ACCOUNT/NORMAL, ORDER/NORMAL) → 설계가 언어와 무관하게 옮겨졌다는 확인 |
| **입력 검증 오류 모양이 세 언어가 다르다** | step10 화면 붙이며 | 빈 이름으로 `POST /tickets`: Node 400 Problem Details + `errors[]`, Python 422 + `detail` 배열, Spring 400 Boot 기본 JSON(`detail` 없음). 업무 오류(404·503)만 맞췄고 검증 오류는 step00 부터 계약 밖 → 화면이 셋 다 읽게 하고 → 다음 날 **세 언어 400 + `errors[]` 로 통일** |
| SSE 가 프록시에서 모이는 조건 | step10 (가짜 백엔드로 실측) | nginx 1.29: 버퍼링만 on 은 흘렀고, **버퍼링 on + gzip** 이면 토큰 10개가 끝에 한꺼번에(첫→끝 0.00s). `proxy_buffering off` 면 gzip 이 켜져도 흐름. 앱 헤더 `X-Accel-Buffering: no` 는 Python·Node 만 보냄 |
| readiness 가 부하에 흔들린다 | step10 | 부하 평균 700+ 에서 Ollama `/v1/models` 가 3초를 넘겨 ready 503, 그동안 앱은 초안을 정상 생성 → 쿠버네티스면 트래픽이 끊긴다. → **503 은 db 만, LLM·임베딩 down 은 200 + `degraded`** 로 세 언어 변경 (공유 의존성이 흔들리면 모든 인스턴스가 빠진다) |
| 초안 끝에 NOT_FOUND 문구 | step10 실제 초안 (Node) | 근거 4개로 답을 다 쓰고 마지막에 "관련 문서를 찾지 못했습니다." + 라틴 섞임("잠gasggs") → `needsReview=false` 로 통과. 화면에서는 그대로 답변 칸에 들어간다 → **`not_found_mixed` 규칙 추가** (저장된 실제 초안 105개: 사고 2건만 걸림, 오탐 0. 길이 기준 첫 설계는 짧은 답을 놓쳐서 문장 기준으로) |
| **운영 중 DB 가 내려가면 Node 프로세스가 죽는다** | step10 후속 (컨테이너 실측) | 풀에서 놀던 커넥션이 `57P01` 을 받아 `pg` 풀이 `'error'` 이벤트 → 듣는 사람이 없어 프로세스 종료 (재시작 9 → 17). Python·Spring 은 ready 503 만. → `pool.on('error')` 로 고침, 재시작 0 |
| 기동 때 DB 가 없으면 세 언어 모두 종료 | step10 후속 | Python 12s(코드 3)·Node 12s·Spring 17s. fail fast 는 정상 → compose 에 `restart: unless-stopped`, DB 가 뜬 뒤 19~50초에 스스로 ready |
| DB 장애 응답이 세 언어 다르다 | step10 후속 | `GET /tickets`: Python text/plain 500, Node 500 Problem Details, Spring Boot JSON 500 을 **36초 뒤** (Hikari 기본 30초) → 세 언어 **503 + `stage: "db"`**, Hikari 5초 |
