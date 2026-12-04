# 07. LLMOps / AI 인프라 운영

> 목표: AI 서비스를 **운영·유지보수**할 수 있게 된다 — 지표, 대시보드, 알림, 부하 테스트, 장애 훈련, Runbook, 모델 교체.
> 선행: [04 RAG](../04-rag/README.md), [06 평가·가드레일](../06-eval-guardrail/README.md), [Ollama 가이드](../docs/ollama.md), [개념 15](../00-concepts/README.md#15-llmops)
> 상태: ✅ 예제 + 실습 (2026-12-02) · 개발 PC(M2) 에서 Ollama + Prometheus + Grafana + k6

## 운영 대상과 모니터링 구성

```mermaid
flowchart LR
    U["상담원 화면 / k6 부하"] --> APP["ops_app.py :8002<br/>06 v3 파이프라인<br/>/assistant/draft · /health · /metrics"]
    APP --> LLM["Ollama :11434<br/>qwen2.5:7b (LLM)<br/>bge-m3 (임베딩)"]
    APP --> PG[("PostgreSQL + pgvector :5433")]
    PROM["Prometheus :9090<br/>5초마다 수집 + 알림 규칙 5개"] -. "/metrics" .-> APP
    GRAF["Grafana :3000<br/>'고객지원 AI 운영' 대시보드"] --> PROM
    RB["runbook/<br/>알림별 대응 절차"] -. "알림의 runbook 링크" .- PROM
```

운영자는 이 그림의 **각 박스가 살아있는지, 느려지지 않는지, 고장 나면 어디부터 보는지**를 알아야 한다.

## 핵심 개념

### 기존 운영 vs AI 서비스 운영

| 기존 백엔드 | AI 서비스에서 추가로 보는 것 | 이 단계의 지표 |
| --- | --- | --- |
| 응답 시간 | + **TTFT** (첫 글자까지), 글자 생성 속도 | `llm_ttft_seconds`, `llm_request_seconds`, `llm_tokens_total` |
| 동시 접속 | + LLM 서버 **대기열** (밀림) | `llm_inflight_requests` |
| 에러율 | + 검색 실패, LLM 실패, **품질 저하**(에러 없이 이상한 답) | `llm_requests_total{outcome}`, `guardrail_violations_total` |
| 코드 배포·롤백 | + **모델 교체·롤백**, 프롬프트 버전 | `llm_model_info{model}`, [model-swap.md](model-swap.md) |
| CPU·메모리 | + GPU 메모리, KV 캐시 (vLLM `/metrics`) | 개발 PC Ollama 는 미제공 → 앱에서 측정 |

### 성능 지표 (꼭 외울 것)

| 지표 | 의미 | 나빠지면 |
| --- | --- | --- |
| TTFT | 요청 → 첫 글자 | 대기열, 긴 프롬프트(RAG 문서 과다), 모델 로딩 |
| tokens/s | 글자 생성 속도 | GPU 부족, 동시 요청 과다 |
| p95 / p99 | 느린 요청 상위 5% / 1% | **평균은 숨긴다** (실습 ex01: 평균 21.5s vs p95 85.4s) |
| 처리 중 요청 수 | 밀림 | 용량 부족 → 요청 제한·증설 |
| 검색 시간 | 임베딩 + pgvector | 임베딩 서버 부하, 인덱스 |

### 공공기관 환경에서 추가로 신경 쓸 것

- **망분리 / 폐쇄망**: 모델 파일, Docker 이미지(`docker save/load`), 패키지(휠)를 **반입** → [Python 패키지 관리](../docs/python-packages.md), [Ollama 가이드](../docs/ollama.md#폐쇄망에서는-공공기관-환경). 이 단계의 이미지 버전도 고정(prom/prometheus:v3.7.3, grafana/grafana:12.3.0)
- **보안**: 프롬프트·응답 로그에 개인정보 → 06 마스킹 후 로그. 지표에는 내용을 넣지 않는다(라벨에 질문 금지)
- **운영 산출물**: [Runbook](runbook/README.md), [장애 보고서 템플릿](runbook/incident-report-template.md), 정기 점검(평가셋 재실행)
- **변경 관리**: 모델·프롬프트 교체도 변경 요청 → 평가셋 → 승인 → 반영 → 롤백 계획 ([model-swap.md](model-swap.md))

## 파일

| 파일 | 내용 | Spring 로 치면 |
| --- | --- | --- |
| [`ops_app.py`](ops_app.py) | 06 v3 파이프라인 + 스트리밍(TTFT) + 지표 7종 + 진짜 헬스체크 + 검색/LLM 장애 503 | Actuator + Micrometer |
| [`docker-compose.ops.yml`](docker-compose.ops.yml) | Prometheus + Grafana (버전 고정) | |
| [`monitoring/prometheus.yml`](monitoring/prometheus.yml) | 수집 대상 (host.docker.internal:8002) | |
| [`monitoring/alerts.yml`](monitoring/alerts.yml) | 알림 5개 (앱 다운, LLM·검색 실패, p95, 가드레일 위반, 문서 없음 비율) — 각각 runbook 링크 | |
| [`monitoring/alerts.test.yml`](monitoring/alerts.test.yml) | 알림 규칙 단위 테스트 (`promtool test rules`) — `NoDocRateHigh` 5개 상황 | 2026-12-04 추가 |
| [`monitoring/grafana/`](monitoring/grafana/) | 데이터소스·대시보드 자동 등록 (패널 10개) | |
| [`loadtest/k6_draft.js`](loadtest/k6_draft.js) | k6 부하: 동시 1 → 3명 | JMeter / nGrinder |
| [`chaos_drill.py`](chaos_drill.py) | Ollama 를 내렸다 올리며 503·헬스체크·지표·회복 기록 | |
| [`runbook/`](runbook/README.md) | 첫 5분 절차 + 알림별 대응 5개 + 장애 보고서 템플릿 | 운영 매뉴얼 |
| [`model-swap.md`](model-swap.md) | 모델 교체 절차 + 실제 교체 평가 결과 | 변경 관리 |

## 실행

```bash
docker compose up -d --wait                                         # DB (루트)
python 04-rag/02_ingest.py                                          # 문서 (처음 한 번)
docker compose -f 07-llmops/docker-compose.ops.yml up -d            # Prometheus + Grafana
uvicorn ops_app:app --app-dir 07-llmops --port 8002                 # 계측된 앱

curl -s localhost:8002/health
curl -s localhost:8002/assistant/draft -H 'Content-Type: application/json' \
  -d '{"question":"불량이면 반품 사유 코드는 뭘로 해요?"}' | python3 -m json.tool --no-ensure-ascii
open http://localhost:3000/d/support-ai                              # 대시보드
open http://localhost:9090/alerts                                   # 알림 상태

k6 run 07-llmops/loadtest/k6_draft.js                               # 부하 (5~7분)
python 07-llmops/chaos_drill.py                                     # 장애 훈련 (Ollama 잠깐 중지)
LOCAL_LLM_MODEL=gemma3:4b python 06-eval-guardrail/run_eval.py v3   # 모델 교체 평가

docker compose -f 07-llmops/docker-compose.ops.yml down             # 끄기
```

## 실습 (`practice/`) — 내가 직접 입력해서 만들기

| 순서 | 실습 | 할 일 | 정답본 |
| --- | --- | --- | --- |
| 1 | [`ex01_metrics.py`](practice/ex01_metrics.py) | Histogram·Counter 정의, 가짜 요청 100건 기록, **평균 vs p95** (LLM 없음) | `solutions/ex01_metrics.py` |
| 2 | [`ex02_alert_rules.yml`](practice/ex02_alert_rules.yml) | 알림 규칙 3개 작성 → `promtool check rules` 로 검사 | `solutions/ex02_alert_rules.yml` |

## 실제로 돌려본 결과 (2026-12-02, M2 24GB, 다른 작업으로 PC 부하 높음)

### 모니터링 스택

| 확인 | 결과 |
| --- | --- |
| `promtool check config / rules` | ✅ 알림 규칙 5개 |
| Prometheus 수집 대상 | ✅ `support-ai up` |
| Grafana | ✅ 데이터소스 정상, 대시보드 "고객지원 AI 운영" 자동 등록 |
| `/health` | ✅ `{"llm": "ok (0.40.19)", "db": "ok (chunks=17)"}` |

### 부하 테스트 (k6, 동시 1 → 3명, 약 5분 30초)

| 지표 | 값 | 해석 |
| --- | --- | --- |
| 요청 수 / 실패 | **9건** / 0% | 분당 약 1.7건. 개발 PC 7B 의 처리 능력이 이 정도 |
| 초안 지연 (k6, 클라이언트) | 중앙값 80s, p95 90s, 최대 92s | 임계값(p95 < 180s) 통과 — 개발 PC 기준이라 느슨하게 잡음 |
| **TTFT p95** (서버) | **111s** | 전체 p95(113s) 와 거의 같다 → 시간 대부분이 **첫 글자 전 대기** (프롬프트 처리 + 순서 대기) |
| 토큰 (입력 / 출력) | 4,659 / 133 | 초안 1건에 입력 약 780 (RAG 문서), 출력 약 22 → **입력 처리 비용이 지배적** |
| **검색 p95** | **25.5s** | 평소 1초 미만. 임베딩이 **같은 Ollama 에서 LLM 생성 뒤에 줄 서서** 느려짐 |
| 처리 중 요청 최대 | 2 | 밀림 발생 |
| 알림 | `LlmSlowP95` **firing**, `NoDocRateHigh` pending | 실제 부하에서 알림 동작. NoDoc 은 9건 중 3건(33%)인데 pending → ~~요청이 적은 구간의 비율 알림은 흔들린다~~ **규칙 버그였다** (2026-12-04, 아래 교훈 8) |

### 장애 훈련 (chaos_drill.py — Ollama 중지)

| 단계 | 1차 | 2차 (수정 후) |
| --- | --- | --- |
| `/health` | 503 `llm: down: ConnectError` | 503 (같음) |
| 사용자 응답 | **503, 1.5s** "문서 검색을 할 수 없습니다" | 503, 2.8s |
| 지표 | `search_error` +1 | `search_error` +1 |
| **알림 `LlmErrors`** | ❌ **안 울림** | ✅ **firing** |
| 복구 | 앱 재기동 없이 정상화 (장애 29s) | 정상화 (37s) |
| 복구 후 첫 요청 | 52.7s (평소 2s) — 모델 재로딩 | 41.9s |

### 모델 교체 평가 (qwen2.5:7b → gemma3:4b)

| | 통과 | 평균 | 판단 |
| --- | --- | --- | --- |
| qwen2.5:7b (2회 연속) | 10/10, 10/10 | 24.5s / 38.9s | 유지 |
| gemma3:4b | 9/10 (범위 밖 질문에 지어냄) | 57.5s | **반려** → [model-swap.md](model-swap.md) |

## 관찰한 것 (운영에 중요)

1. **알림은 실제 장애로 시험해야 한다.** 문법 검사(promtool)를 통과한 규칙이 실제 장애에서 안 울렸다. 오류 카운터가 첫 오류 때 1 로 "처음 생겨서" `increase()` 가 0. → 라벨을 0 으로 미리 생성. [장애 보고서](runbook/incidents/2026-12-02-alert-not-firing.md)
2. **LLM 장애가 검색 장애로 먼저 나타난다.** 임베딩이 같은 Ollama 라서. 처음 코드는 이걸 처리 안 해서 500 이 날 뻔 → 검색 단계도 503 + `search_error`. 운영에서는 **임베딩 서버 분리** 검토.
3. **TTFT ≈ 전체 시간.** 느림의 원인은 글자 생성이 아니라 첫 글자 전 대기(입력 처리·순서). 개선 순서: 넣는 문서 줄이기(k, 조각 크기) → 동시 처리 제한 → 서빙 증설.
4. **한 서버에 LLM·임베딩·다른 작업을 같이 두면 서로 느려진다.** 같은 요청이 평소 13초 → 부하 시 200초. 운영 서빙 서버는 전용으로.
5. **재시작 직후 첫 요청은 느리다** (40~50초) → 복구 절차에 워밍업 포함 ([Runbook 02](runbook/02-llm-down.md)).
6. **작은 모델이 빠르다는 보장은 없다.** gemma3:4b 가 qwen2.5:7b 보다 느렸고(같은 GPU 에 모델 여럿) 범위 밖 질문에 지어냈다 → 교체는 평가셋으로 판단.
7. **인프라 자체도 죽는다.** 훈련 중 Docker Desktop 이 종료돼 DB·모니터링이 같이 내려갔다 (원인 미상, PC 과부하 의심). 재기동 후 볼륨 데이터는 유지. 모니터링이 감시 대상과 같은 곳에 있으면 같이 죽는다 → 운영에선 모니터링을 분리.
8. **비율 알림은 라벨 짝짓기를 확인한다** (2026-12-04). `increase(x{outcome="no_doc"}) / increase(x)` 는 PromQL 이 **라벨이 같은 시계열끼리** 나눠서 `no_doc / no_doc = 1` 이 됐다 — no_doc 한 건이면 "100%". 33% 에서 pending 이던 진짜 이유. `promtool check rules` (문법)는 통과했고, `promtool test rules` (가짜 시계열로 결과 확인)로 재현·고침: 양쪽 `sum without (outcome)` + 10분 10건 미만이면 판정 안 함. 테스트 [`alerts.test.yml`](monitoring/alerts.test.yml) 5개 (33% 안 울림, 100% 울림, 2건 100% 안 울림, 09 세 언어 중 python 만, 0건)

## 체크리스트

- [x] TTFT, p95 를 설명하고 대시보드에서 찾을 수 있다 (TTFT p95 111s ≈ 전체)
- [x] 부하를 늘렸을 때 어떤 지표가 먼저 나빠지는지 관찰 (TTFT, 검색 시간, 처리 중 요청)
- [x] LLM 서버를 내렸을 때 사용자 응답(503 1.5s)·헬스체크·알림 확인 — 알림 미발생 버그 발견·수정
- [x] 장애 시나리오 Runbook 5개 + 장애 보고서 실제 작성 1건
- [x] 모델 교체 → 평가셋 비교 → 판단(반려) 한 번 해 봄
- [x] 폐쇄망 반입 절차 (패키지·모델·이미지) 문서화
- [ ] 실습 ex01~02 직접 풀기
- [ ] 운영 GPU 서버(vLLM)의 `/metrics`(큐 길이, KV 캐시) 수집 — 개발 PC 에선 불가

## 다음 단계

→ [08. 통합](../08-integration/README.md): 01~07 을 서비스 한 벌로, 그리고 Java · Node.js 로 옮길 설계서
