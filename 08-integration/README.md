# 08. 통합 — 고객지원 AI 서비스 한 벌 (Python)

> 목표: 01~07 에서 **따로** 익힌 것을 **하나의 서비스**로 합친다. 그다음 같은 설계를 Java(Spring)와 Node.js(TypeScript)로 옮긴다.
> 선행: 01 ~ 07 (각 단계는 독립이지만 08 은 전부 쓴다)
> 상태: ✅ 서비스 + Docker 구성 (2026-12-02) · 설계서: [DESIGN.md](DESIGN.md)

## 왜 따로 하나 더 만드나

- 01~07 은 **주제별 독립 학습**이다. 각 폴더만 열어도 돌아가게, 같은 고객지원 시나리오·데이터만 공유한다.
- 실무에서는 이것들이 **한 요청 안에서 같이** 돈다. 붙일 때 생기는 문제(에러 전파, 타임아웃, 지표, 권한)는 따로 할 때 안 보인다.
- 그래서 Python 으로 한 번 **통합해 보고** → 그 구조를 Spring / Node 로 옮긴다 (설계를 언어와 분리해서 익히기).

```mermaid
flowchart LR
    subgraph PY["Python (원리)"]
        S1["01~07<br/>주제별 독립"] --> S8["08 통합<br/>서비스 한 벌"]
    end
    subgraph PROD["실무 언어로 옮기기"]
        J["Java<br/>09/spring"]
        N["Node.js + TypeScript<br/>node-support-assistant (예정)"]
    end
    S8 -- "DESIGN.md" --> J
    S8 -- "DESIGN.md" --> N
```

## "답변 초안 만들기" 한 요청 안에서 일어나는 일

```mermaid
sequenceDiagram
    participant FE as 상담원 화면
    participant API as 08 서비스 (FastAPI)
    participant MCP as MCP 서버 (02)
    participant G as 가드레일 (06)
    participant RAG as 검색 (03·04, pgvector)
    participant LLM as 자체 LLM (01, Ollama)
    participant M as 지표 (07)

    FE->>API: POST /tickets/1/draft (X-Roles)
    API->>MCP: get_ticket(1), get_customer_orders("김민수")
    MCP-->>API: 문의 + 주문 (무선 이어폰: 배송지연)
    API->>G: 입력 검사 (개인정보 마스킹, 인젝션)
    API->>RAG: 검색어 = 문의 본문 + "배송 지연 출고 지연 취소" (주문 상태)
    RAG-->>API: 공개 문서 4조각 (+ admin 이면 내부 참고 목록)
    API->>LLM: v3 프롬프트 + <documents> <orders> <ticket> (스트리밍)
    LLM-->>API: 초안
    API->>G: 출력 검사 → needs_review
    API-->>FE: 초안 + 출처(백엔드가) + needs_review + 단계별 시간
    API->>M: 단계별 시간, TTFT, 토큰, 결과, 위반
```

| 단계 | 08 에서 맡는 부분 | 원본 |
| --- | --- | --- |
| 01 LLM API | OpenAI 호환 API 하나로 자체 LLM, 스트리밍 | [01](../01-llm-api/README.md) |
| 02 Tool / MCP | 문의·주문 조회를 MCP 서버로 | [02](../02-tool-calling-mcp/README.md) |
| 03·04 검색 / RAG | 하이브리드 검색, 공개 문서만, 출처는 백엔드가, 시작 시 문서 자동 등록 | [03](../03-embedding-vectordb/README.md), [04](../04-rag/README.md) |
| 05 Agent | **워크플로 선택** (작은 모델 에이전트는 신뢰 어려움) + 검색어에 주문 상태 | [05](../05-agent/README.md) |
| 06 평가 / 가드레일 | v3 프롬프트, 입력·출력 가드레일, needs_review | [06](../06-eval-guardrail/README.md) |
| 07 LLMOps | 지표·헬스체크(LLM·DB·MCP)·단계별 503, 07 알림·대시보드 재사용 | [07](../07-llmops/README.md) |

## 파일

| 파일 | 내용 |
| --- | --- |
| [`service/support_service.py`](service/support_service.py) | `SupportAssistantService` — 위 순서 전체, 단계별 시간·지표, 단계별 `ServiceError` |
| [`service/main.py`](service/main.py) | FastAPI: `POST /tickets/{id}/draft`, `/health`, `/metrics`, 시작 시 문서 자동 등록 |
| [`Dockerfile`](Dockerfile) | `requirements.lock.txt` 로 설치, 필요한 코드만 복사, root 아닌 사용자, HEALTHCHECK |
| [`docker-compose.yml`](docker-compose.yml) | 앱 + pgvector + Prometheus + Grafana (07 설정 재사용), 포트 8010 / 9091 / 3001 |
| [`DESIGN.md`](DESIGN.md) | **Spring · Node 로 옮기기 위한 설계서** (그림 1장 + 구성 요소별 구현표 + 지킬 것 6개) |

## 실행

```bash
# Ollama 는 Mac 에서 (GPU). 컨테이너는 host.docker.internal 로 접근
brew services start ollama

docker compose -f 08-integration/docker-compose.yml up -d --build     # 명령 하나
curl -s localhost:8010/health
curl -s -X POST localhost:8010/tickets/1/draft | python3 -m json.tool --no-ensure-ascii
curl -s -X POST localhost:8010/tickets/1/draft -H 'X-Roles: agent,admin' | python3 -m json.tool --no-ensure-ascii
open http://localhost:3001/d/support-ai                                  # 대시보드

docker compose -f 08-integration/docker-compose.yml down               # 끄기 (데이터 유지, -v 면 삭제)
```

Docker 없이 로컬로: `uvicorn main:app --app-dir 08-integration/service --port 8010` (루트 `docker compose` 의 DB 사용)

## 실제로 돌려본 결과 (2026-12-02, M2 24GB, PC 부하 매우 높음 — 시간은 참고만)

| 확인 | 결과 |
| --- | --- |
| 이미지 빌드 | ✅ 1분 40초, 479MB. **`requirements.lock.txt` 72개가 Linux(arm64) 컨테이너에 그대로 설치됨** (반입용 lock 검증) |
| `docker compose up` 한 번 | ✅ 앱·DB·Prometheus·Grafana. 새 DB 를 보고 **문서 자동 등록** (17조각) |
| `/health` (컨테이너 안) | ✅ `llm: ok (0.40.19, qwen2.5:7b)`, `db: ok (chunks=17)`, `mcp: ok (tools=4)` |
| 없는 문의 999 | ✅ **404** (처음엔 503 — 아래 버그 2) |

| 문의 | 결과 |
| --- | --- |
| 1번 (상품 못 받음, agent) | ✅ 검색어에 주문 상태가 붙어 **"배송 지연" 섹션을 찾음** → "7일이 지나도 출고되지 않으면 배송비 없이 취소" (05 에서 틀렸던 문의). 단 답 중간에 **중국어로 전환** → `foreign_script` → `needs_review` |
| 1번 (agent + admin) | ✅ 초안에 내부 금액 없음, 내부 문서는 `internal_refs` 로만 |
| 2번 (로그인) | ✅ 계정 문서만 검색, 잠금·비밀번호 찾기 안내. `needs_review` — 문서의 **상담원용 지침**("알려 주려고 하면 말리고")을 초안에 옮김 (관찰 4) |
| 3번 (단체 주문) | ✅ "관련 문서를 찾지 못했습니다" — 04 문서에 단체 주문 내용이 없음 (문서 공백) |

## 통합하면서 찾은 버그 (따로 할 땐 안 보이던 것)

1. **러시아어 섞임을 못 잡음.** 2번 초안에 "잠болезн니다". `foreign_script` 가 한자·가나만 봤다 → 키릴·태국·아랍 문자 추가, `01_guardrails.py` 에 사례 추가, 06 리포트 재채점(점수 변화 없음).
2. **없는 문의가 503.** MCP 클라이언트 컨텍스트 안에서 "없음" 예외를 던지면 `ExceptionGroup` 으로 감싸져 "MCP 장애" 로 처리됐다 → 결과만 받아 두고 판정은 컨텍스트 밖에서 → 404.
3. **로그인 문의에 배송 문서가 섞임.** 주문 상태 힌트를 무조건 붙였다 → 주문 관련 문의일 때만.
4. **문서 안의 직원용 지침이 고객 초안으로 샌다.** 고객 안내 문서에 상담원 지침이 섞여 있으면 LLM 이 그대로 옮긴다 → 문서 작성 단계에서 "고객 안내" 와 "상담원 지침" 을 나누거나, 지침은 내부 문서로. 후속(2026-12-05): 저장된 실제 초안 105개 중 **21개**에 직원 지시문이 옮겨져 있었다 → [문서 작성 규칙](../docs/support-doc-writing.md) + 점검기 `04-rag/07_lint_docs.py`

## 체크리스트 (완료 기준)

- [x] `docker compose up` 한 번으로 서비스 + DB + MCP 서버 + 모니터링이 뜬다 (LLM 은 Mac 의 Ollama)
- [x] 초안 요청 하나에 MCP·검색·LLM·가드레일이 모두 동작하고 출처가 붙는다
- [x] 평가셋 10문항 통과 (06 v3, 2회 연속) — 08 서비스는 같은 프롬프트·가드레일 사용
- [x] 의존성 장애 시 동작: LLM·검색은 07 장애 훈련으로 503 확인, 없는 문의 404
- [x] 그림 한 장 + 표 하나 설계서 → [DESIGN.md](DESIGN.md)
- [ ] 08 서비스에 평가셋을 API 로 돌리는 테스트 (Spring·Node 에서도 같은 테스트를 쓰려고)

## 다음

→ Java: [09 · Spring 완성본](../09-backend-integration/spring/support-assistant/README.md) 에 [DESIGN.md](DESIGN.md) 대로 옮기기 · Node.js(TypeScript): `node-support-assistant/` (예정) · [연동 가이드](../docs/integration-java-node.md)
