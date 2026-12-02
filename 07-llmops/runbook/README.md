# 장애 대응 Runbook

> Runbook = "이 알림이 오면 무엇을 어떤 순서로 보는가" 를 적은 문서. 새벽에 처음 보는 사람도 따라 할 수 있게 쓴다.
> 알림 규칙: [`../monitoring/alerts.yml`](../monitoring/alerts.yml) · 대시보드: Grafana "고객지원 AI 운영"

## 첫 5분 공통 절차

```mermaid
flowchart TD
    A["알림 수신"] --> B["영향 범위 확인<br/>Grafana: 요청 수·오류·p95"]
    B --> C["/health 확인<br/>curl localhost:8002/health"]
    C -- "llm: down" --> R2["02 LLM 서버 장애"]
    C -- "db: down" --> R5["05 DB·검색 장애"]
    C -- "응답 없음" --> R1["01 API 다운"]
    C -- "UP 인데 느림" --> R3["03 지연"]
    C -- "UP, 빠름, 답이 이상" --> R4["04 품질 저하"]
    R1 & R2 & R3 & R4 & R5 --> REC["조치 → 회복 확인 → 장애 보고서"]
```

| 알림 | Runbook | 첫 명령 |
| --- | --- | --- |
| `SupportAiDown` | [01 API 다운](01-api-down.md) | `lsof -nP -iTCP:8002 -sTCP:LISTEN` |
| `LlmErrors` | [02 LLM 서버 장애](02-llm-down.md) | `curl localhost:11434/api/version` |
| `LlmSlowP95` | [03 지연](03-slow.md) | Grafana 처리 중 요청 · TTFT |
| `GuardrailViolations`, `NoDocRateHigh` | [04 품질 저하](04-quality.md) | 최근 변경 이력 (모델·프롬프트·문서) |
| (헬스체크 db: down) | [05 DB·검색 장애](05-db-search.md) | `docker compose ps` |

장애가 끝나면 → [장애 보고서 템플릿](incident-report-template.md)  ·  실제 작성 예: [2026-12-02 알림이 울리지 않음](incidents/2026-12-02-alert-not-firing.md)

## 원칙

- **먼저 복구, 원인은 나중에.** 재기동·롤백으로 서비스를 살리고, 로그·지표는 그 전에 캡처해 둔다.
- 사용자 응답은 **빨리 실패**(503 + 안내 문구)가 오래 매달리는 것보다 낫다.
- 모델·프롬프트·문서 변경도 장애 원인이 된다 → 변경 이력이 첫 확인 대상.
- 개인정보가 있는 로그·프롬프트는 장애 보고서에 그대로 붙이지 않는다 (마스킹).
