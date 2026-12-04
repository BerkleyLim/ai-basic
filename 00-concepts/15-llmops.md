# 15. LLMOps

> [← 개념 목록](README.md) · [← 평가](14-evaluation.md)

> ✅ 직접 해 봄 (2026-12-02): Prometheus·Grafana·알림, k6, 장애 훈련, Runbook, 모델 교체 평가 → [07 단계](../07-llmops/README.md)
> ✅ 세 언어로 옮겨 봄 (2026-12-03~04): 같은 지표 이름·헬스체크·Docker, DB·LLM 장애 실측 → [09 step09](../09-backend-integration/README.md), [step10 후속](../09-backend-integration/frontend/README.md#후속-2026-12-04-화면이-찾은-것-두-가지를-세-백엔드에-반영)

LLM 기능을 **운영**하기 위한 모든 것. 기존 DevOps/백엔드 운영 지식의 연장선이다. 새로운 건 "에러 없이 200 이 나가는데 답이 틀린" 품질 장애와, GPU 하나에 몰리는 느린 의존성(LLM)이다.

> 비유: DevOps (Actuator + Micrometer + Prometheus + 알림 + 장애 대응 절차서). 거기에 "답의 품질" 이라는 지표가 하나 더 붙는다.

## 1. 지표 — 무엇을 재나

| 지표 | 왜 | 이 저장소 이름 |
| --- | --- | --- |
| 요청 결과 | 성공·실패·검토 필요·문서 없음 비율 | `llm_requests_total{outcome}` |
| 지연 (전체, 첫 글자) | LLM 은 느리다. 사용자는 **첫 글자(TTFT)** 를 기다린다 | `llm_request_seconds`, `llm_ttft_seconds` |
| 토큰 | 자체 LLM 은 돈 대신 GPU 시간. 입력 토큰이 비용을 지배 (RAG 문서) | `llm_tokens_total{kind}` |
| 단계별 시간 | 느린 게 LLM 인가 검색인가 | `rag_search_seconds` |
| 가드레일 위반 | 품질 장애는 에러로 안 보인다 | `guardrail_violations_total{rule}` |

- 오류 라벨은 **0 으로 미리 만든다**. 처음 생긴 카운터는 `increase()` 가 0 이라 첫 장애에 알림이 안 울린다 (07 실측)
- 세 언어가 지표 이름을 글자까지 맞추면 알림·대시보드를 그대로 재사용한다 (09)

## 2. 헬스체크 — live 와 ready 를 나눈다

| | 묻는 것 | 실패하면 | 비유 |
| --- | --- | --- | --- |
| **liveness** `/health/live` | 프로세스가 살아 있나 (의존성 안 봄) | 컨테이너 **재시작** | Actuator `livenessState` |
| **readiness** `/health/ready` | 지금 트래픽을 받아도 되나 | 로드밸런서에서 **빼기만** | Actuator `readinessState` |

- ready 의 503 은 **DB 만**. LLM·임베딩이 죽으면 200 + `"degraded": ["llm"]` (09 step10 에서 바꿈). 모든 인스턴스가 같이 쓰는 의존성을 readiness 에 걸면, 그게 흔들릴 때 **모든 인스턴스가 빠져** AI 와 상관없는 문의 목록까지 멈춘다
- liveness 에 의존성을 넣으면 LLM 장애 → 앱 재시작 → 재시작 루프

## 3. 장애 때 앱이 어떻게 행동해야 하나

| 상황 | 기대 동작 | 실측에서 틀렸던 것 |
| --- | --- | --- |
| 기동 때 DB 없음 | 빨리 죽고 (fail fast) **재시작 정책**이 다시 띄움 | compose 에 `restart` 가 없어 죽은 채로 남음 |
| 운영 중 DB 장애 | 버틴다. ready 503, 요청은 503 `stage: "db"` | Node 는 프로세스가 죽음 (`pg` 풀 `'error'` 이벤트), Spring 은 응답까지 36초 (연결 대기 기본 30초) |
| LLM·임베딩 장애 | 초안만 503 + `stage`, 나머지 기능은 정상 | 지표 `llm_error`·알림으로 본다 |
| 품질 저하 (모델·프롬프트 교체 후) | HTTP 는 200 — **평가셋·위반 지표**로만 보인다 | → [14 평가](14-evaluation.md) |

**의존성 장애는 503 + 어느 단계인지(`stage`)**, 우리 코드 버그는 500. 화면·LB·재시도 정책이 둘을 구분한다.

## 4. 알림 — 사람을 언제 부르나

- "무엇이 **얼마 동안** 이상하면" (`for: 5m`). 순간 튀는 값으로 부르지 않는다
- 비율 알림은 분자·분모의 라벨을 맞춘 뒤 나눈다 (`sum without (outcome)`), 요청이 적으면 판정하지 않는다. 안 그러면 한 건으로 "100%" 가 된다 (07 `NoDocRateHigh` 버그)
- 알림 규칙도 코드 → `promtool check` (컴파일) + `promtool test rules` (단위 테스트, 가짜 시계열). [alerts.test.yml](../07-llmops/monitoring/alerts.test.yml)
- 알림마다 **Runbook** 링크 (무엇을 어떤 순서로 볼지) → [07 runbook](../07-llmops/runbook/README.md)

## 5. 바꾸기 — 모델·프롬프트·문서

- 모델 교체 = 평가셋 점수 + 지연·토큰 지표를 **교체 전과 비교**하고 판단. 작은 모델이 더 빠르다는 보장도 없다 (07 실측) → [모델 교체 절차](../07-llmops/model-swap.md)
- 프롬프트는 버전을 올리고 이유를 남긴다. 가드레일 규칙도 프롬프트 문구를 따라 바뀐다 (`prompt_leak`)
- 이미지·의존성은 버전 고정, 재현 가능한 빌드 (멀티 스테이지, lock 파일)

---

[← 개념 목록](README.md) · [← 평가](14-evaluation.md)
