# 04. 품질 저하 (`GuardrailViolations`, `NoDocRateHigh`)

**증상**: 에러는 없는데 답이 이상하다 — 가드레일 위반 증가, "관련 문서 없음" 급증, 상담원 수정률 증가.
AI 서비스에서 가장 알아채기 어려운 장애다 (HTTP 200 이 나간다).

## 확인 순서

1. **최근 변경 이력**: 모델 교체? 프롬프트 수정? 문서 재적재? 임베딩 모델 변경? (변경 관리 대장)
2. **위반 종류** (Grafana "가드레일 위반" 패널): `foreign_script` → 모델 문제, `internal_leak` → 권한·근거 문서 문제, `password_request` → 프롬프트 문제
3. **평가셋 재실행**: `python 06-eval-guardrail/run_eval.py v2` → 평소 점수와 비교 (회귀 테스트)
4. `NoDocRateHigh` 는 **10분에 10건 이상**일 때만 판정한다 (2026-12-04). 요청이 적은 시간대의 "2건 중 2건" 은 알림이 아니라 상담원 화면·로그로 본다
5. "관련 문서 없음" 급증이면 → 문서 수 확인 `SELECT count(*) FROM rag.chunks`, 임베딩 모델 이름 확인 `SELECT DISTINCT embedding_model FROM rag.chunks`

| 원인 | 단서 | 조치 |
| --- | --- | --- |
| 모델 교체 후 품질 저하 | 교체 직후부터, 평가 점수 하락 | **이전 모델로 롤백** ([모델 교체 절차](../model-swap.md)) |
| 프롬프트 변경 | 특정 위반 급증 | 이전 프롬프트 버전으로 롤백 |
| 문서 적재 실패 | chunks 0 또는 급감 | 적재 배치 재실행 (`04-rag/02_ingest.py`) |
| 임베딩 모델 불일치 | `embedding_model` 이 2종 이상 | 전체 재적재 (질문·문서 같은 모델) |
| 인젝션 공격 | 특정 문서가 근거에 반복 | 해당 문서 격리 ([06 injection_test](../../06-eval-guardrail/injection_test.py)) |
