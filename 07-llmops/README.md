# 07. LLMOps

> 목표: AI 기능을 **운영 가능한 서비스**로 만든다. 기존 백엔드 운영 경험이 가장 많이 쓰이는 단계.
> 선행: [04](../04-rag/README.md) ~ [06](../06-eval-guardrail/README.md), [개념 15](../00-concepts/README.md#15-llmops)
> 상태: 📝 계획

## 핵심 개념

### 기존 운영 vs LLM 운영

| 기존 백엔드 | LLM 기능에서 추가로 보는 것 |
| --- | --- |
| 요청 로그, 응답 시간 | + **프롬프트 / 응답 내용**, 토큰 수 |
| 서버 비용 | + **요청당 토큰 비용** (사용량에 정비례) |
| 에러율 | + `max_tokens` 잘림, `refusal`, 품질 저하 |
| 코드 배포 | + **프롬프트 버전** 배포 |
| 캐시 | + 프롬프트 캐싱 (API 기능), 응답 캐싱 (Redis) |
| rate limit (내가 거는 것) | + **LLM 제공사 rate limit** (내가 걸리는 것) |

### 주요 항목

- **관측(Observability)**: 요청 단위 트레이스 (검색 → LLM 호출 → 툴 호출) 를 한 화면에서. Langfuse, OpenTelemetry 등
- **비용**: 모델 선택(opus/sonnet/haiku), effort, 프롬프트 캐싱, 배치 API(50% 할인)
- **캐싱**: 반복 질문은 Redis 로 (→ [DB 노트](../docs/notes/ai-project-db.md))
- **안정성**: 타임아웃, 재시도, 폴백 모델, 서킷브레이커
- **비동기 처리**: 문서 등록(임베딩)처럼 무거운 작업은 큐 + 워커
- **배포**: Docker Compose (API + PostgreSQL/pgvector + Redis)

## 실습 계획

| 파일 | 내용 |
| --- | --- |
| `docker-compose.yml` | API + Postgres(pgvector) + Redis + Langfuse |
| `tracing.py` | LLM 호출 트레이싱 |
| `cost.py` | usage 로그 → 요청별/일별 비용 계산 |
| `cache.py` | Redis 응답 캐싱 + 프롬프트 캐싱 비교 |
| `prompts/` | 프롬프트 파일 버전 관리 |

## 체크리스트

- [ ] 요청 하나의 전체 흐름(검색 → LLM)을 트레이스로 확인
- [ ] 일별 토큰 비용 집계
- [ ] 캐시 적중 시 비용/응답시간 비교
- [ ] Docker Compose 로 전체 서비스 기동

## 다음

→ 실전 프로젝트: [고객지원 AI 어시스턴트](../docs/notes/rag-support-assistant.md) (별도 저장소 예정)
