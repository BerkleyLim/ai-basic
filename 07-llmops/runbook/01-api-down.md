# 01. 초안 API 다운 (`SupportAiDown`)

**증상**: Prometheus `up{job="support-ai"} == 0`, 화면에서 "초안 만들기" 가 연결 실패.

## 확인 순서

```bash
lsof -nP -iTCP:8002 -sTCP:LISTEN          # 1. 프로세스가 떠 있나
curl -s -m 5 localhost:8002/health        # 2. 떠 있다면 응답하나 (멈춤 = 스레드 고갈 의심)
tail -50 <앱 로그>                          # 3. 마지막 에러 (ImportError, 포트 충돌, OOM)
```

| 원인 | 단서 | 조치 |
| --- | --- | --- |
| 프로세스 종료 | LISTEN 없음 | 재기동 (`uvicorn ops_app:app --app-dir 07-llmops --port 8002`), 운영은 systemd/컨테이너 재시작 정책 |
| 포트 충돌 | `address already in use` | 점유 프로세스 확인 후 정리 |
| 의존성 누락 | `ModuleNotFoundError` | 배포한 환경이 lock 과 같은지 (`pip check`, [패키지 관리](../../docs/python-packages.md)) |
| 요청이 전부 매달림 | LISTEN 은 있는데 /health 도 무응답 | LLM 호출 타임아웃 확인 (연결 3초 / 생성 300초). 워커 수 늘리기 |

**회복 확인**: `/health` 200, Grafana `up` 1, 요청 수 그래프 재개.
