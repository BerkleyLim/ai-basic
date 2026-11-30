# 01. LLM API

Claude API 기본 사용법과 FastAPI 연동.

| 파일 | 내용 |
| --- | --- |
| `common.py` | 클라이언트, 모델, 공통 옵션 |
| `01_basic.py` | 기본 호출, system 프롬프트, 토큰 사용량 |
| `02_stream.py` | 스트리밍 출력 |
| `03_structured.py` | Pydantic 스키마로 JSON 구조화 출력 |
| `app.py` | FastAPI `/chat`, `/chat/stream` |

## 실행

```bash
# 저장소 루트에서
cp .env.example .env   # ANTHROPIC_API_KEY 입력
uv sync

uv run python 01-llm-api/01_basic.py
uv run python 01-llm-api/02_stream.py
uv run python 01-llm-api/03_structured.py

uv run uvicorn app:app --app-dir 01-llm-api --reload
curl -X POST localhost:8000/chat -H 'Content-Type: application/json' -d '{"message":"안녕"}'
curl -N -X POST localhost:8000/chat/stream -H 'Content-Type: application/json' -d '{"message":"FastAPI 장점 알려줘"}'
```

## 핵심 정리

- 응답 `content`는 블록 리스트다. `type == "text"`인 블록만 골라서 쓴다.
- 비용은 토큰 단위로 나간다. `response.usage`로 입력/출력 토큰을 확인한다.
- 응답이 길거나 채팅 UI라면 스트리밍을 쓴다.
- 백엔드에서 결과를 쓸 거면 자유 텍스트 대신 구조화 출력(JSON)을 쓴다.
- `stop_reason`을 먼저 확인한다 (`end_turn`, `max_tokens`, `refusal` ...).
