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
| 00 | 기존 서비스: 문의 CRUD (AI 없음) | ✅ | 📝 | 📝 |
| 01 | LLM 답변 초안 + LLM 교체 구조 (자체 LLM 기본) | ✅ (01, 01b) | 📝 | 📝 |
| 02 | 초안 스트리밍 (SSE, TTFT) | ✅ | 📝 | 📝 |
| 03 | 문의 자동 분류 (JSON 스키마 구조화 출력 → 검증 → 저장) | ✅ | 📝 | 📝 |
| 04 | 주문 조회를 붙인 정확한 초안 (워크플로, 검색어에 주문 상태) | 📝 | 📝 | 📝 |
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
| Node.js + TypeScript | [node/](node/README.md) |
| Python (FastAPI) | [python/](python/README.md) |
