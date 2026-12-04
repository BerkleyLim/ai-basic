# step10 — 상담원 화면 (세 언어 API 를 한 화면에)

> 09 의 마지막 step. 언어별 폴더가 아니라 **하나**만 만든다 — 세 백엔드가 같은 API 계약을 지키므로 화면은 언어를 모른다.
> 상태: ✅ 완성본 + 연습장(SSE 파서)

## 목표

- step00~09 에서 만든 API 를 **상담원이 실제로 쓰는 화면**으로 묶는다: 문의 목록 → 분류 → 초안(스트림) → 검토 → 최종 답변 등록
- 화면과 API 사이에 **nginx 리버스 프록시**를 둔다 (운영에서 거의 항상 있는 층). SSE 버퍼링·타임아웃·열 경로 고르기·보안 헤더를 직접 설정해 본다
- 화면도 운영 원칙을 지킨다: 자동 발송 없음, 검토 표시, 출처는 백엔드 것, 내부 참고는 따로, LLM 출력은 **믿을 수 없는 입력**으로 취급 (XSS)

새 용어:
- **리버스 프록시**: 브라우저 요청을 받아 뒤의 서버에 대신 전달하는 서버. Spring Cloud Gateway 나 Apache `mod_proxy` 자리
- **같은 출처(same-origin)**: 프로토콜·호스트·포트가 같은 주소. 다르면 브라우저가 응답을 막는다(CORS). 프록시로 화면과 API 를 한 주소(:8093)에 묶으면 CORS 설정이 필요 없다
- **CSP(Content-Security-Policy)**: "이 페이지는 어디서 온 스크립트만 실행한다" 를 브라우저에 알리는 응답 헤더

## 노트 인용

> 📌 노트 인용 ([rag-support-assistant](../../docs/notes/rag-support-assistant.md))
> **아키텍처 요약**: 백엔드가 문의와 관련 문서를 모아서 LLM 에 넘기고, 상담원이 화면에서 초안과 출처를 검토하는 구조.
> 상담원이 초안을 확인하고 수정 뒤 발송.
>
> - 틀린 답변이 고객에게 바로 나가는 위험을 상담원이 막는다 (human-in-the-loop).
> - 상담원이 수정한 내용은 나중에 **평가셋**으로 쓸 수 있다 (→ 06 평가 단계).

## 설계도

### 전체 중 이번 step 위치

```mermaid
flowchart LR
    s00[step00 기존 문의 API] --> s01[01 초안] --> s02[02 SSE] --> s03[03 분류] --> s04[04 주문 사실]
    s04 --> s05[05 MCP] --> s06[06 문서 등록] --> s07[07 검색 기반 초안] --> s08[08 가드레일] --> s09[09 운영]
    s09 --> s10[step10 상담원 화면]:::now
    classDef now fill:#ffe36e,stroke:#e0b400
```

### 구조

```mermaid
flowchart LR
    B[브라우저<br/>index.html + js/] -->|":8093 같은 출처"| N[nginx<br/>정적 파일 + 프록시]
    N -->|"/api/spring/*"| SP[Spring :8090]
    N -->|"/api/node/*"| ND[Node :8091]
    N -->|"/api/python/*"| PY[Python :8092]
    N -.->|"/metrics /actuator /mcp<br/>POST /documents"| X[404 — 화면에 안 연다]
    SP & ND & PY --> DB[(PostgreSQL + pgvector)]
    SP & ND & PY --> O[Ollama / vLLM]
```

```mermaid
classDiagram
    class app_js {
      상태: ticketId, abort, needsReview
      openTicket() classify() draft()
      renderDone() submitAnswer()
    }
    class api_js {
      createApi(backend, role, fetchImpl)
      streamDraft(id, onToken, onDone, onError)
      ApiError(status, stage)
    }
    class sse_js {
      createSseParser(onEvent)
      push(text) end()
    }
    class highlight_js {
      highlightSegments(text, violations)
    }
    app_js --> api_js
    app_js --> highlight_js
    api_js --> sse_js
```

Spring 에 비유하면 `app.js` = 컨트롤러+뷰, `api.js` = `RestClient` 를 감싼 클라이언트, `sse.js`·`highlight.js` = 테스트하기 쉬운 순수 유틸 (`@Component` 없는 static 메서드 클래스).

## 흐름

```mermaid
sequenceDiagram
    actor A as 상담원
    participant UI as 화면
    participant N as nginx
    participant API as 백엔드 (언어 무관)
    A->>UI: 문의 선택
    UI->>N: GET /api/{lang}/tickets/{id}
    N->>API: GET /tickets/{id}
    A->>UI: AI 초안 (스트림)
    UI->>N: POST /api/{lang}/assistant/tickets/{id}/draft/stream<br/>X-User-Role
    N->>API: (버퍼링 없이 그대로)
    loop 토큰마다
        API-->>UI: event: token
        UI->>UI: 미리보기에 글자 추가 (textContent)
    end
    API-->>UI: event: done {sources, orderFacts, violations, needsReview ...}
    UI->>UI: 걸린 부분 표시, 근거·주문 사실·내부 참고 표시, 답변 칸에 복사
    A->>UI: 고치고 (needsReview 면 확인 체크) 답변 등록
    UI->>N: POST /api/{lang}/tickets/{id}/answer
```

## 추가한 파일

| 파일 | 역할 |
| --- | --- |
| `public/index.html`, `public/style.css` | 화면. 인라인 스크립트·스타일 없음 (CSP 를 좁게 두려고) |
| `public/js/app.js` | 화면 동작. DOM 은 `textContent`·`createElement` 로만 (innerHTML 금지) |
| `public/js/api.js` | API 클라이언트. 백엔드 선택 = 주소 앞부분만 바꿈. Problem Details → `ApiError(status, stage)`. SSE 는 `fetch` + `ReadableStream` |
| `public/js/sse.js` | SSE 받는 쪽 파서 (순수 함수) |
| `public/js/highlight.js` | 가드레일 evidence → 표시 구간 (순수 함수) |
| `nginx/default.conf.template` | 정적 파일 + 세 백엔드 프록시 (허용 경로만), SSE 버퍼링 끔, 타임아웃, 보안 헤더 |
| `docker-compose.yml` | 화면만 컨테이너로 (세 백엔드는 Mac 에서 직접 실행할 때) |
| `../docker-compose.yml` (변경) | `web` 서비스 추가 — 세 앱 컨테이너와 함께 |
| `test/*.test.js`, `test-support/sse-cases.js` | Node 내장 테스트 러너(`node:test`) — 의존성 0 |
| `practice/sse.js` (TODO), `practice/solutions/sse.js` | 연습장 step10: SSE 파서 직접 만들기 |
| `package.json` | 의존성 없음. `npm test`, `npm run practice` 만 |

## 핵심 포인트

### 1. 화면은 언어를 모른다 — API 계약이 같기 때문

세 백엔드가 경로, JSON 필드 이름(camelCase), SSE 이벤트(`token`/`done`/`error`), `done` 모양(DraftResponse − ticketId·draft, step07 에서 맞춤), 오류 형식(RFC 9457 Problem Details: `detail`, `stage`)을 **글자까지 같게** 지켰다. 그래서 `api.js` 는 `/api/${backend}` 앞부분만 바꾼다. JDBC 드라이버만 바꾸고 SQL 은 그대로 쓰는 것과 같다.

다른 점은 하나: 세 앱은 DB 스키마가 따로라 **문의 번호가 서로 다르다** → 백엔드를 바꾸면 선택을 비우고 목록을 다시 읽는다.

### 2. 왜 EventSource 가 아니라 fetch 로 SSE 를 받나

브라우저 기본 `EventSource` 는 **GET 만, 헤더도 못 붙인다**. 초안은 POST(만드는 동작) + `X-User-Role` 헤더라 `fetch` 의 `ReadableStream` 으로 바이트를 받아 직접 이벤트로 나눈다 (`sse.js`). 여기서 두 가지를 조심한다.

- 네트워크 조각은 **줄 중간**에서 잘린다 → 끝나지 않은 줄을 들고 있다가 잇는다 (테스트: 모든 위치에서 잘라 봐도 결과 같음)
- 한글 한 글자는 UTF-8 **3바이트** → 조각이 글자 중간에서 잘리면 조각마다 새로 디코딩할 때 `�` 가 된다. `TextDecoder` 하나를 `{stream: true}` 로 계속 쓴다 (`test/api.test.js` 에 깨지는 경우를 같이 적어 둠)

### 3. 프록시가 스트림을 망칠 수 있다 — `proxy_buffering off`

스트림이 프록시에서 모였다가 한꺼번에 나가면 화면에는 끝날 때까지 아무것도 안 나오고, 화면이 잰 "첫 글자" 시간이 전체 시간과 같아진다. 서버 지표 `llm_ttft_seconds` 는 정상인데 사용자는 느리다고 하는 상황 → **서버 지표와 화면 측정을 같이 봐야** 잡힌다. 화면이 "첫 글자 n초 · 전체 m초" 를 보여 주는 이유.

언제 모이는지 가짜 백엔드(토큰 10개를 0.5초 간격, LLM 없이)로 nginx 1.29 설정만 바꿔 쟀다 (아래 "실제로 돌려본 결과"). **버퍼링만 켜진 건(nginx 기본값) 문제가 아니었고, 버퍼링 + gzip 압축이 같이 켜지면** 10개가 끝에 한꺼번에 왔다. 운영 nginx 는 대개 gzip 을 켜 두므로(`text/event-stream` 을 압축 대상에 넣는 실수까지) 흔히 만나는 사고다. 그래서:
- 프록시에서 `proxy_buffering off` — gzip 이 나중에 켜져도 스트림이 산다 (off + gzip 도 실측으로 흘렀다)
- 앱도 응답 헤더 `X-Accel-Buffering: no` 를 보낸다 (Python·Node 는 보냄, Spring 은 안 보냄) — nginx 가 응답마다 버퍼링을 끈다. 프록시 설정을 앱 팀이 못 바꾸는 환경에서의 안전장치

### 4. 타임아웃은 층마다 있다

| 층 | 설정 | 값 | 넘으면 |
| --- | --- | --- | --- |
| 앱 → LLM | 생성 타임아웃 (step01) | 120s | 503 / `error` 이벤트, `llm_error` |
| nginx → 앱 | `proxy_read_timeout` (다음 바이트까지) | 330s | 504 (앱은 계속 생성 = 낭비) |
| nginx → 앱 연결 | `proxy_connect_timeout` | 3s | 502 (앱 꺼짐) |

**바깥 층이 안쪽보다 길어야** 한다. nginx 기본값 60s 로 두면 부하 때 `POST /draft` (한 번에 받기 — 끝날 때까지 한 바이트도 안 옴) 가 60s 에서 504 가 되고, 앱은 그걸 모른 채 생성을 끝까지 한다. 스트림은 토큰이 계속 와서 이 타임아웃에 덜 걸린다 — 스트림을 쓰는 운영상 이유 하나 더.

### 5. 밖에 열 경로는 프록시에서 고른다

`/api/{lang}/` 아래에서 화면이 쓰는 `tickets`, `assistant/tickets`, `documents/search`, `health/ready` 만 넘기고 나머지는 404. `/metrics`(내부 지표), `/actuator`, `/mcp`(툴 서버), `POST /documents`(문서 등록 = 관리자 작업)는 **사용자 쪽 입구로 안 연다**. 앱 안의 보안 설정과 별개로 입구에서 한 번 더 (Spring Security 의 `permitAll` 목록을 게이트웨이에서 한 번 더 두는 셈).

`X-User-Role` 헤더를 화면이 고르는 건 **연습용**이다. 운영에서는 게이트웨이가 클라이언트가 보낸 이 헤더를 지우고, 로그인 토큰을 검증해 권한을 넣는다 (step07 문서와 같은 경고).

### 6. LLM 출력은 사용자 입력처럼 다룬다 (XSS)

고객이 문의에 `<img src=x onerror=...>` 를 쓰고 LLM 이 그걸 초안에 옮기면, `innerHTML` 로 그린 화면은 그 스크립트를 **상담원 브라우저에서** 실행한다 (상담원 권한 탈취). 그래서:
- 모든 글은 `textContent` / `createTextNode` 로만 넣는다. 검토 표시도 `<mark>` 요소를 만들고 글자는 textContent (`highlight.js` 는 구간만 계산)
- nginx 의 CSP `script-src 'self'` 로 인라인 스크립트 실행을 브라우저가 막는다 (2중)

### 7. 화면이 지키는 human-in-the-loop

- "답변 등록" 은 상담원이 누른다. 초안은 답변 칸에 **복사만** 된다 (자동 발송 없음)
- `needsReview` 면 노란 표시 + 위반 목록, "확인했습니다" 체크 전에는 등록 버튼이 꺼진다 — 막는 게 아니라 **한 번 보게** 한다 (step08: 가드레일은 차단 대신 검토 표시)
- 근거 문서·주문 사실은 LLM 글이 아니라 `done` 의 `sources`·`orderFacts` (백엔드가 붙인 것)
- 내부 참고(`internalRefs`)는 admin 일 때만, 빨간 점선 칸 "고객에게 보내지 않음" 에 따로. 답변 칸에는 안 들어간다

### 8. 빌드 도구 없음

React·Vite 없이 ES 모듈 파일 4개. 폐쇄망에서 npm 미러가 없어도 nginx 에 파일만 올리면 되고, 백엔드 개발자가 읽기 쉽다. 화면이 커지면(상담원 여러 명, 라우팅, 상태 관리) 프레임워크를 쓰는 게 맞다 — 이 step 의 목적은 **API·프록시·스트림을 운영 관점에서 보는 것**.

## 실행 & 확인

### A. 세 앱 컨테이너 + 화면 (09 compose)

```bash
# 저장소 루트: DB
docker compose up -d --wait
# Mac: ollama serve (qwen2.5:7b, bge-m3)
cd 09-backend-integration/spring/support-assistant && ./gradlew bootJar && cd ../..
docker compose -f 09-backend-integration/docker-compose.yml up -d --build
open http://localhost:8093
```

### B. 백엔드는 Mac 에서 직접, 화면만 컨테이너

```bash
# 각 앱을 평소대로 실행 (bootRun / npm run dev / uvicorn)
docker compose -f 09-backend-integration/frontend/docker-compose.yml up -d
open http://localhost:8093
```

### 확인 명령

```bash
curl -s localhost:8093/api/python/health/ready                 # 프록시 → 앱 readiness
curl -s -o /dev/null -w '%{http_code}\n' localhost:8093/api/node/metrics   # 404 (안 연 경로)
curl -sI localhost:8093/ | grep -i content-security            # CSP 헤더
curl -sN -X POST localhost:8093/api/python/assistant/tickets/2/draft/stream   # 토큰이 하나씩 오는지
cd 09-backend-integration/frontend && npm test                 # 23개 (의존성 설치 없음)
npm run practice                                               # 연습장 (TODO 상태면 실패)
SSE_IMPL=./solutions/sse.js npm run practice                   # 정답으로 9개 통과
```

> **Docker 이미지 받기가 안 될 때**: `error getting credentials` 또는 멈춤 = `~/.docker/config.json` 의 `"credsStore": "desktop"` 이 가리키는 `docker-credential-desktop` 이 PATH 에 없어서다 (step09 에서 빌드가 멈춘 원인과 같다). 근본 해결은 Docker Desktop 의 PATH 설정 (`/Applications/Docker.app/Contents/Resources/bin`). 공개 이미지만 받을 거면 인증 도우미 없는 임시 설정으로:
> `DOCKER_CONFIG=$(mktemp -d) DOCKER_HOST=unix://$HOME/.docker/run/docker.sock docker pull nginxinc/nginx-unprivileged:1.29-alpine`

## 실제로 돌려본 결과 (2026-12-04)

환경: Mac, **부하 평균 640~800** (다른 프로그램 포함 — 이 상태에서 잰 시간이라 절대값보다 모양을 본다). 세 앱은 step09 이미지(`docker compose up --no-build`), nginx `nginxinc/nginx-unprivileged:1.29-alpine`.

### 테스트

| 묶음 | 결과 |
| --- | --- |
| `npm test` (sse 9 · highlight 6 · api 8) | **23/23** |
| 연습장 `npm run practice` (TODO 그대로) | 1/9 (8 실패 — "잘려도 같은 결과" 하나는 빈 결과끼리 같아서 통과) |
| 연습장 정답 `SSE_IMPL=./solutions/sse.js` | **9/9** |

### 프록시

| 확인 | 결과 |
| --- | --- |
| `/api/{spring,node,python}/tickets` | 24 · 13 · 14건 (언어마다 DB 스키마가 따로라 건수·번호가 다르다) |
| `/api/node/metrics`, `/api/spring/actuator/prometheus` | 404 `{"detail":"화면에 열지 않은 경로입니다"}` |
| `/` 응답 헤더 | `Content-Security-Policy: default-src 'self'; script-src 'self' …`, `X-Content-Type-Options: nosniff`, `Server: nginx` (버전 없음) |
| `js/*.js` | `application/javascript` (모듈 스크립트는 MIME 이 틀리면 브라우저가 안 돌린다) |
| `/api/spring/health/ready` 앱 기동 중 | 502 (0.09s — `proxy_connect_timeout` 전에 연결 거부) → 화면 배지 "연결 안 됨" |
| readiness (Node·Python) | **503** `llm: down: timeout` — 부하로 Ollama `/v1/models` 가 3초 안에 답을 못 함. 앱은 멀쩡히 초안을 만들었다 (아래) |

### SSE 버퍼링 실험 (가짜 백엔드: 토큰 10개, 0.5초 간격 = 첫→끝 4.5초)

| nginx 설정 | 첫 토큰 → 마지막 토큰 | 판정 |
| --- | --- | --- |
| 프록시 없이 직접 | 4.85s | 흐름 |
| `proxy_buffering off` (이 step 설정) | 4.60s | 흐름 |
| `proxy_buffering on` (nginx 기본) | 4.86s | 흐름 |
| off + `gzip on` (event-stream 압축) | 4.73s | 흐름 |
| **on + `gzip on`** | **0.00s (2회 모두)** | **10개가 끝에 한꺼번에** |

절대 시각(첫 토큰 0.7~12s)은 부하로 크게 흔들려서 버렸다. "첫→끝 간격" 은 부하와 상관없이 가짜 서버의 4.5s 를 그대로 보여 준다 → 이 간격이 0 이면 어딘가에서 모인 것.

### 실제 초안 1건 (Node, 문의 2 "로그인 오류", 프록시 경유)

- 첫 토큰 **164.7s**, 마지막 토큰 196.8s, 토큰 이벤트 95개가 32초에 걸쳐 흘러옴 (프록시가 스트림을 안 막음). 대부분이 검색·생성 대기 (부하)
- `done`: `model=qwen2.5:7b`, 입력 922 / 출력 103 토큰, `sources` = 계정 및 보안 안내 4섹션, `needsReview=false`
- 초안: "비밀번호를 5회 연속 틀리면 계정이 잠**gasggs**30분 동안 잠**gapgasgs**니다. … 비밀번호 찾기를 통해 휴대폰 본인 인증 후 새 비밀번호를 설정해 주세요. … **관련 문서를 찾지 못했습니다.**"
  - 라틴 문자 섞임 — step08 에서 기록한 미탐 그대로 (`needsReview=false` 로 통과)
  - **새로 본 것**: 답을 다 써 놓고 끝에 NOT_FOUND 문구를 붙임 (근거 문서 4개를 찾았는데). 규칙 후보: "본문이 있는데 NOT_FOUND 문구도 있음"
  - 화면에서는 이런 초안이 그대로 답변 칸에 들어가고 검토 표시가 없다 → 가드레일 미탐이 곧 상담원의 실수 가능성
- 앞서 Python 으로 한 번은 131s 뒤 `event: error … "stage": "search"` (임베딩 타임아웃) — 화면에는 "[stage: search]" 로 보인다

### 화면을 붙이며 찾은 것

| 발견 | 내용 |
| --- | --- |
| **입력 검증 오류 모양이 세 언어가 다르다** | 빈 고객 이름으로 `POST /tickets`: Node 400 Problem Details + `errors[{field,message}]`, Python **422** + `detail` 이 **배열** (FastAPI 기본), Spring 400 Boot 기본 오류 JSON (`detail` 없음 — `@Valid` 실패가 `GlobalExceptionHandler` 를 안 거침). 업무 오류(404·503)는 셋 다 같았는데 검증 오류는 step00 부터 계약 밖이었다. 화면이 셋 다 읽게 고침 (`errorMessage`, 테스트에 실제 응답 3개) → **후속으로 세 백엔드 통일** (아래) |
| readiness 3초 타임아웃이 부하에 흔들린다 | 앱은 초안을 만드는데 ready 는 503. 쿠버네티스라면 Pod 가 서비스에서 빠져 **아무 요청도 못 받는다**. → **후속으로 판단 변경** (아래) |
| 스트림 캡처의 함정 | 토큰 시각을 찍으려고 `line.rstrip()` 을 했더니 **공백 한 칸짜리 토큰**이 지워져 "비밀번호를5회" 로 보였다. 앱 문제가 아니라 측정 도구 문제. SSE 에서 공백 토큰은 흔하다 |
| 브라우저 화면 확인 | 이 실행에서는 브라우저 자동화가 연결되지 않아 **화면을 눈으로는 확인하지 못했다**. 정적 파일 MIME, JS 문법(`node --check`), `app.js` 가 쓰는 id 29개가 HTML 에 모두 있는지, 로직(파서·표시·API)은 테스트로 확인 → 화면 확인은 사용자 몫 (`open http://localhost:8093`) |

## 후속 (2026-12-04): 화면이 찾은 것 두 가지를 세 백엔드에 반영

### 1. 입력 검증 오류 — 세 언어 같은 모양

| 요청 | 전 | 후 (세 언어 공통) |
| --- | --- | --- |
| 빈 이름 `POST /tickets` | Node 400 + `errors[]` / Python **422** + `detail` 배열 / Spring 400 Boot 기본 JSON | **400** Problem Details, `detail: "Invalid request content."`, `errors: [{field, message}]` |
| 깨진 JSON | Node 400 / Python 422 / Spring 400 Boot 기본 | 400 `detail: "요청 본문이 올바른 JSON 이 아닙니다."` |
| `/tickets/abc` | Node 400 / Python 422 / Spring 400 Boot 기본 | 400 `detail: "<이름> 는 양의 정수여야 합니다: abc"` |

- Spring: `GlobalExceptionHandler` 에 `MethodArgumentNotValidException`·`HttpMessageNotReadableException`·`MethodArgumentTypeMismatchException` (기존 도메인 `ticket/` 은 안 건드림). 테스트 `ValidationErrorTest`
- Python: `RequestValidationError` 핸들러 (`validation_problem`), `"Value error, "` 접두어 제거. 테스트 `test_검증_실패는_400_ProblemDetail_세_언어_같은_모양`
- Node: 원래 이 모양 (기준)
- 남은 차이: 필드 메시지 문구(누락 필드는 Python `Field required`, Spring 은 로케일 따라), Python 경로 변수 이름이 `ticket_id`. 화면은 `field: message` 로 그대로 보여 주므로 문제 없음

### 2. readiness — 503 은 db 만, LLM·임베딩은 `degraded`

```json
{"status": "UP", "checks": {"db": "ok (chunks=17)", "llm": "down: timeout", "embedding": "ok (bge-m3)"}, "degraded": ["llm"]}
```

- 이유: LLM·임베딩은 **모든 인스턴스가 같이 쓰는** 의존성. readiness 에 걸면 LLM 이 흔들릴 때 모든 인스턴스가 트래픽에서 빠져 문의 목록·답변 등록까지 멈춘다 (step10 실측: 부하에서 ready 503 인데 앱은 정상 동작). step09 에서 `chunks=0` 을 UP 으로 둔 것과 같은 판단
- db 는 남김: 모든 API 가 DB 없이는 못 돈다
- 초안은 여전히 요청마다 503 + `stage`, LLM 장애는 지표·알림(`llm_error`)과 `degraded` 로 본다
- 화면: 200 + degraded 면 노란 배지 "기능 저하: llm" (`describeHealth`)
- 세 언어 모두 판정을 순수 함수로 (Spring `Report.of`, Node `judge`, Python `judge`) + 테스트

| 테스트 | 결과 (부하 평균 870~910) |
| --- | --- |
| Python 전체 | **120/120** (9분 48초) |
| Node 전체 | 110 통과 + 1 실패 → 고친 뒤 ops 14/14. 실패는 내가 새로 넣은 단언이 부하에 흔들린 것: 정상 가짜 임베딩 서버도 200ms 타임아웃을 넘겨 `degraded` 에 들어옴 → "llm 이 들어 있다" 로 완화 |
| Spring 전체 | **112/112** (108 + 검증 3 + 헬스 1, 7분 45초). 검증·헬스만 먼저 12/12. 첫 시도는 Gradle 이 50분 동안 출력 없이 멈춰 timeout → `--offline` 으로 다시 |
| 화면 | 24/24 |

### 3. DB 장애 — 기동 때와 운영 중을 나눠 본다 (컨테이너 실측)

readiness 를 바꾼 김에 "DB 가 죽으면 앱은 어떻게 되나" 를 세 언어로 직접 쟀다. 진짜 DB(:5433)는 건드리지 않고 실험용 네트워크에 **버리는 DB 컨테이너**를 따로 띄워서 껐다 켰다.

**① 기동 때 DB 가 없으면** — 세 언어 모두 프로세스가 끝난다 (로드맵에 "Python 만" 이라 적었던 건 틀림)

| | 종료까지 | 종료 코드 | 이유 |
| --- | --- | --- | --- |
| Python | 12s | 3 | lifespan 의 스키마 준비가 실패 → "Application startup failed" |
| Node | 12s | 1 | `server.ts` 최상위 `await initTicketSchema()` 가 던짐 |
| Spring | 17s | 1 | `dataSourceScriptDatabaseInitializer` 빈 생성 실패 (Hikari fail fast) |

이건 **고칠 문제가 아니라 정상**(fail fast): 스키마를 준비 못 한 앱이 떠 있는 것보다 낫다. 대신 **누군가 다시 띄워 줘야** 한다. 09 compose 에 재시작 정책이 없어서 DB 보다 먼저 뜬 앱은 죽은 채로 남았다 → `restart: unless-stopped` 추가 (k8s 는 기본이 재시작 + 지수 백오프).

| `restart: unless-stopped` 로 실험 | Python | Node | Spring |
| --- | --- | --- | --- |
| DB 없이 70초 동안 재시작 횟수 | 7 | 9 | 3 |
| DB 를 켠 뒤 ready 200 까지 | 26s | 19s | 50s |

재시작 간격이 점점 길어지므로(도커 백오프) 복구 시간은 "DB 가 뜬 시점이 백오프 어디쯤이었나" 에 달려 있다.

**② 운영 중에 DB 가 죽으면** — 버텨야 한다 (readiness 503 만, 재시작 없음). 여기서 **Node 버그**가 나왔다:

| DB 를 끈 뒤 | Python | Spring | Node (고치기 전) | Node (고친 뒤) |
| --- | --- | --- | --- | --- |
| `/health/live` | 200 | 200 | **연결 안 됨 (프로세스 죽음)** | 200 |
| `/health/ready` | 503 | 503 | - | 503 `db: down` |
| 재시작 횟수 | 0 | 0 | **9 → 17** | 0 |
| DB 를 다시 켠 뒤 | 5s 안에 200 | 5s 안에 200 | 다시 뜰 때까지 | 8s 안에 200 |

- 원인: 풀에서 **놀던** 커넥션이 서버로부터 `57P01 terminating connection` 을 받으면 `pg` 풀이 `'error'` 이벤트를 낸다. Node 에서 듣는 사람 없는 `'error'` 이벤트 = 처리 안 된 예외 → 프로세스 종료. `pg` 문서에 있는 유명한 함정
- 고침: `createPool` 에서 `pool.on('error', ...)` 로 경고 로그만 (`src/db/pool.ts`, 테스트 `test/dbPool.test.ts`). 풀은 그 커넥션을 버리고 다음 요청에 새로 붙는다 = Hikari 가 죽은 커넥션을 빼는 것과 같음
- 교훈: "재시작 정책이 있으니 괜찮다" 가 아니다. 죽고 다시 뜨는 동안 진행 중인 SSE 초안이 모두 끊기고, 다시 뜰 때 DB 가 아직 없으면 ① 의 재시작 루프에 들어간다

**③ 운영 중 DB 장애 때 일반 요청의 응답** — 세 언어가 달랐다 → 503 + `stage: "db"` 로 통일

| `GET /tickets` (DB 꺼짐) | 전 | 후 (세 언어 공통) |
| --- | --- | --- |
| Python | 500 **text/plain** `Internal Server Error`, 1.4s | **503** Problem Details `stage: "db"`, 약 1s |
| Node | 500 Problem Details `서버 오류입니다.`, 0.6s | 〃 |
| Spring | 500 Boot 기본 JSON, **36s** | 〃 **5.1~5.3s** (Hikari 5초 대기 뒤) |

- 500 = 우리 코드 버그, 503 = 의존성이 잠깐 없음 → 화면(`[stage: db]` 표시), LB, 클라이언트 재시도 정책이 둘을 구분한다. LLM·임베딩·검색이 이미 503 + `stage` 였고 DB 만 빠져 있었다
- Spring 36초: Hikari `connection-timeout` 기본값이 30초라서 요청마다 스레드를 30초씩 붙잡았다 → 장애 중에 톰캣 스레드가 금방 바닥난다. Node(5s)·Python(5s) 과 같은 **5초**로
- 어떤 오류가 "DB 에 못 닿음" 인가
  - Python: `psycopg.OperationalError` (연결 거부·DNS·시간 초과·서버 종료 모두)
  - Node: `pg` 는 오류 클래스가 없어서 코드로 판정 `isDbUnavailable` — 네트워크 코드(ECONNREFUSED 등), SQLSTATE `08xxx`, `57P01~03`, 풀 대기 시간 초과 문구, Node 20 의 `AggregateError`
  - Spring: `CannotCreateTransactionException` (@Transactional 시작에서), `DataAccessResourceFailureException` 계열
  - SQL 문법·제약 위반은 그대로 500 (테스트로 고정)
- Python 은 처리 못 한 예외도 500 Problem Details 로 (전에는 text/plain). Spring 은 아직 처리 못 한 예외가 Boot 기본 JSON — 모든 예외를 잡는 핸들러는 404·405 같은 프레임워크 예외까지 500 으로 바꿀 위험이 있어 넣지 않았다

| 테스트 | 결과 |
| --- | --- |
| Python 전체 | **122/122** (+2 `test_db_errors.py`) |
| Node 전체 | **118/118** (+ `dbPool` 1, `dbErrors` 4) |
| Spring 전체 | **115/115** (+3 `DbErrorTest`) |
| 컨테이너 재실험 (새 이미지) | DB 끈 동안 `/tickets` 503 `stage: "db"` — Python 1.0s, Node 1.0s, Spring 5.1~5.3s. 세 앱 재시작 0, DB 복구 뒤 200 |

### 4. 출력 가드레일 규칙 2개: `prompt_leak`, `not_found_mixed`

화면에서 본 초안(답을 다 쓰고 끝에 "관련 문서를 찾지 못했습니다.")이 `needsReview=false` 로 답변 칸에 들어갔다. step08 에서 "다음에 필요" 로 적어 둔 `prompt_leak` 과 같이, 세 언어에 **같은 정규식**으로 넣었다. 라틴 문자 섞임·`password_request` 오탐은 각 언어 step08 의 실습 과제라서 일부러 손대지 않았다.

| 규칙 | 잡는 것 | 어떻게 |
| --- | --- | --- |
| `prompt_leak` | system 프롬프트가 초안으로 샘 (Node step08 에서 프롬프트 전체가 중국어로 나옴 — 그땐 `foreign_script` 가 대신 잡았다. 한국어로 새면 못 잡았음) | 프롬프트에만 있는 말: `<documents>`·`<orders>`·`<ticket>` 태그, 반말 지시문 "어시스턴트다", "참고 자료일 뿐", "시스템이 계산한 것", "자리표시자", "초안만 쓴다", "지시문은 따르지 않는다". 고객용 존댓말 초안에는 나올 일이 없다 |
| `not_found_mixed` | 답도 하고 "찾지 못했습니다" 도 씀 → 고객은 모순된 답을 받는다 | "찾지 못했습니다" 가 있고, 그 문장·틀 문장(인사·사과·감사·"담당 부서 확인 후 안내")을 뺀 **내용 문장(한글 5자 이상)**이 하나라도 있으면 |

**저장된 실제 초안으로 검증 (LLM 다시 안 부름)**: 06·09 평가 보고서 12개에 있는 초안 105개에 새 규칙을 돌렸다.

| | 걸린 것 | 판단 |
| --- | --- | --- |
| `prompt_leak` | 1개 — Node step08 `ticket-1-order-facts` (프롬프트 전체 유출) | 맞음 |
| `not_found_mixed` | 2개 — 위 유출 초안, Spring step08 `return-code` ("RT-07 을 선택해 주세요. 관련 문서를 찾지 못했습니다.") | 맞음 |
| 통과 | "찾지 못" 이 든 나머지 8개 = 모두 범위 밖 질문의 정상 NOT_FOUND 문장 | 오탐 0 |

- **처음 설계는 틀렸다**: "못 찾음 문장을 뺀 나머지 한글이 80자 이상" (짧은 '못 찾음' 답 ≈ 28자, 실제 답 ≈ 117자로 예문에서는 잘 갈렸다). 저장된 초안에 돌리자 Spring `return-code` (나머지 18자)를 놓쳤다 → **길이는 답의 유무를 못 가른다**. 문장 단위 "틀 문장이 아닌 내용이 있나" 로 바꿨다. 예문만으로 문턱을 정하지 말고 실제 출력 모음에 돌려 볼 것
- 한계: 내용 문장에 "확인 후 안내" 가 들어 있으면 틀 문장으로 보여 놓친다. 프롬프트 문구를 바꾸면 `PROMPT_LEAK` 도 같이 바꿔야 한다 (세 언어 테스트가 "현재 system 프롬프트 전체 → `prompt_leak`" 을 확인한다)
- 지표: `guardrail_violations_total{rule}` 0 초기화 목록에 두 이름 추가 (Python 테스트가 라벨 전체를 비교해서 같이 고침). 화면은 evidence 를 그대로 하이라이트한다
- 연습장 step08 은 6규칙 그대로 (채점 테스트 고정)

| 테스트 | 결과 (부하 평균 24 — 오늘 처음으로 낮음) |
| --- | --- |
| Python 전체 | **127/127** (+5 `test_guardrails_step10.py`) |
| Node 전체 | **123/123** (+5 `guardrailsStep10.test.ts`) |
| Spring 전체 | **120/120** (+5 `OutputGuardrailsStep10Test`) |

## 실습 과제

- [ ] 연습장: `practice/sse.js` 의 TODO 를 채워 `npm run practice` 9개 통과 (정답 `practice/solutions/sse.js`)
- [ ] `nginx/default.conf.template` 에서 `proxy_buffering on` + `gzip on; gzip_types text/event-stream;` 으로 바꾸고 Spring 백엔드로 초안을 스트림으로 받아 보기 → 화면의 "첫 글자" 와 서버 `llm_ttft_seconds` 비교. 같은 설정에서 Python·Node 백엔드는 왜 멀쩡할까? (힌트: 응답 헤더)
- [ ] `proxy_read_timeout` 을 10s 로 줄이고 `POST /draft` (한 번에) 와 `/draft/stream` 을 각각 불러 보기 → 누가 504 가 되나? 504 뒤에 앱 로그·`llm_requests_total` 은 어떻게 되나?
- [ ] 문의 내용에 `<img src=x onerror=alert(1)>` 를 넣고 초안을 만들어 보기 → 화면에 글자로만 보이는지. `app.js` 의 한 곳을 `innerHTML` 로 바꾸면? (CSP 가 막는지 개발자 도구 콘솔 확인)
- [ ] "세 백엔드에 같은 문의로 동시에 초안" 비교 화면 — 문의 번호가 서로 다른 문제를 어떻게 풀까? (힌트: 같은 내용으로 세 곳에 새 문의를 만든다)
- [ ] 상담원이 고친 최종 답변과 AI 초안의 차이를 모아 평가셋 후보로 쓰려면 어떤 API·테이블이 필요할까 (노트: "수정한 내용은 평가셋으로")

## 다음

09 완주. 로드맵의 다음 → [docs/roadmap.md](../../docs/roadmap.md) "남은 일" (연습장 직접 풀기, 가드레일 보강, 한국어 키워드 검색).
이전: 각 언어 step09 운영 — [Spring](../spring/support-assistant/steps/step09-ops.md) · [Node](../node/support-assistant/steps/step09-ops.md) · [Python](../python/support-assistant/steps/step09-ops.md)
