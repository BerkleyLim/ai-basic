# 02. LLM 서버 장애 (`LlmErrors`)

**증상**: 초안 요청이 503 "AI 서버에 연결할 수 없습니다", 지표 `llm_requests_total{outcome="llm_error"}` 증가, `/health` 의 `llm: down`.

## 확인 순서

```bash
curl -s -m 3 localhost:11434/api/version          # 1. 서빙 서버가 응답하나 (운영: vLLM :8000/health)
ollama ps                                         # 2. 모델이 올라가 있나, GPU 로 도나 (PROCESSOR)
ollama list | grep "$LOCAL_LLM_MODEL"             # 3. 설정된 모델 이름이 실제로 있나 (오타 → 404/502)
tail -50 $(brew --prefix)/var/log/ollama.log      # 4. 서버 로그 (OOM, unknown model architecture)
# 운영 GPU 서버라면: nvidia-smi (GPU 메모리·프로세스), docker logs vllm
```

| 원인 | 단서 | 조치 |
| --- | --- | --- |
| 서빙 프로세스 다운 | `Connection refused` | `brew services start ollama` / vLLM 컨테이너 재시작 |
| 모델 이름 틀림·미설치 | `model not found` (502) | 설정 확인, `ollama pull` (폐쇄망은 반입본으로) |
| 모델 로딩 실패 | `unknown model architecture` | 엔진이 지원하는 모델로 롤백 ([Ollama 가이드](../../docs/ollama.md)) |
| GPU 메모리 부족 | 로그 OOM, `ollama ps` 에 CPU 섞임 | 다른 모델 내리기, 작은 모델·양자화, 동시 처리 수 줄이기 |

**실습 (chaos)**: `python 07-llmops/chaos_drill.py` — Ollama 를 내렸다 올리며 503·지표·헬스체크를 확인한다.
**회복 확인**: `/health` 의 `llm: ok`, 초안 1건 성공, `llm_error`·`search_error` 증가 멈춤.

**재시작 직후 첫 요청은 느리다** (모델 다시 로딩): 실측 평소 2초짜리 요청이 42~53초. 복구 직후 **워밍업 요청**(짧은 질문 1건)을 먼저 보내 사용자가 느린 첫 요청을 겪지 않게 한다.

> 임베딩도 같은 Ollama 를 쓰면 LLM 장애 때 **검색이 먼저 실패**한다 → 화면 문구는 "문서 검색을 할 수 없습니다", 지표는 `search_error`. 운영에서는 임베딩 서버를 분리하는 걸 검토.
