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
└── python/                         Python · FastAPI (01~08 은 주제별 예제, 여기는 같은 서비스를 step 별로)
    ├── support-assistant/          완성본
    └── practice/                   연습장: TODO + pytest 채점
```

```mermaid
flowchart LR
    D["08 DESIGN.md<br/>(언어 무관 설계)"] --> SP["spring/"]
    D --> ND["node/"]
    D --> PY["python/"]
    SP --> FE["프론트 (상담원 화면)"]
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
| 04 | 주문 조회를 붙인 정확한 초안 (워크플로, **업무 규칙은 코드**) | 🔸 | 📝 | 📝 |
| 05 | MCP (문의·주문 조회 툴) | 📝 | 📝 | 📝 |
| 06 | 문서 등록 (청킹, 임베딩, pgvector) | 📝 | 📝 | 📝 |
| 07 | 문서 검색 기반 초안 + 출처 (권한 필터, 출처는 백엔드가) | 📝 | 📝 | 📝 |
| 08 | 평가·가드레일 (06 평가셋을 API 로) | 📝 | 📝 | 📝 |
| 09 | 운영 (지표·헬스체크·Docker) | 📝 | 📝 | 📝 |

- 각 언어 폴더의 README 에 상세 진행 상황.
- 공통 원칙 6가지 (내부 문서는 초안 근거에서 제외, 비밀번호 요구 금지, 업무 규칙은 코드로, 검색어에 주문 상태, 임베딩 장애 = 503, 지표 라벨 0 초기화) → [DESIGN.md](../08-integration/DESIGN.md#옮길-때-꼭-지킬-것-지금까지-실제로-난-사고)

| 언어 | 바로 가기 |
| --- | --- |
| Spring | [완성본](spring/support-assistant/README.md) · [연습장](spring/practice/README.md) |
| Node.js + TypeScript | [node/](node/README.md) · [완성본](node/support-assistant/) · [연습장](node/practice/README.md) |
| Python (FastAPI) | [python/](python/README.md) · [완성본](python/support-assistant/) · [연습장](python/practice/README.md) |

## 세 언어로 만들면서 찾은 것 (2026-12-03)

| 발견 | 어디서 | 내용 |
| --- | --- | --- |
| **SSE 앞 공백 사라짐** | Python 작업 중 Spring 코드에서 | Spring `SseEmitter` 는 `data:` 뒤에 공백 없이 쓴다 → 브라우저가 앞 공백 한 칸을 지워 " 김민수" 가 "김민수" 로 (단어가 붙음). 바이트코드로 확인 → Spring 에 `SseText.encode` 추가 (줄마다 공백 한 칸). Node·Python 은 `data: ` + 내용으로 처음부터 맞음 |
| **Node fetch 는 헤더를 최대 300초만 기다린다** | Node | 내장 `fetch`(undici) 의 `headersTimeout` 기본 300초를 못 바꿈 → 비스트리밍 생성이 5분을 못 넘음 (설정을 600초로 해도 315초에 실패). undici `Agent` 로 연결 5초 / 응답 대기 = 설정값 분리 |
| **시간 초과가 "연결 실패" 로 찍힘** | Spring step04 실측 | 서버는 살아 있고 부하로 느렸는데 로그는 "연결 실패" → 운영자가 잘못된 runbook 으로 감. 원인별 메시지로 분리 |
| **UTC 로 저장된 시각** | Python | DB `now()` 가 UTC → 9시간 차이. 앱에서 시각을 넘기도록 |
| 같은 프롬프트 = 같은 입력 토큰 | 세 언어 | 문의 1 초안 입력 173 토큰, 분류 결과도 세 언어 동일 (REFUND/HIGH, ACCOUNT/NORMAL, ORDER/NORMAL) → 설계가 언어와 무관하게 옮겨졌다는 확인 |

