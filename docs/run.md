# 실행 방법 모음 (치트시트)

> 다 잊었을 때 이 파일만 보고 켜고, 확인하고, 끈다. 설치가 처음이면 [setup.md](setup.md) 먼저.
> 모든 명령은 **저장소 루트**(`ai-basic/`) 기준. Spring 만 `09-backend-integration/spring/support-assistant/` 에서.

## 전체 순서 한눈에

```mermaid
flowchart LR
    A["① Ollama<br/>(자체 LLM :11434)"] --> B["② Docker<br/>(DB :5433, Redis :6379)"]
    B --> C["③ conda 환경<br/>(Python 예제)"]
    B --> D["④ Spring 앱<br/>(:8090)"]
    A --> C
    A --> D
```

| 무엇 | 포트 | 켜기 | 살아있나 확인 | 끄기 |
| --- | --- | --- | --- | --- |
| Ollama (자체 LLM) | 11434 | `brew services start ollama` | `curl localhost:11434/api/version` | `brew services stop ollama` |
| PostgreSQL + Redis | 5433, 6379 | `docker compose up -d --wait` | `docker compose ps` | `docker compose down` |
| Python 예제 | - | `conda activate ai-basic` | 프롬프트에 `(ai-basic)` | `conda deactivate` |
| Spring 앱 | 8090 | `./gradlew bootRun` | `curl localhost:8090/tickets` | `Ctrl+C` |
| MCP 서버 (HTTP 모드) | 8765 | `python 02-tool-calling-mcp/mcp_server/server.py --http` | `python 02-tool-calling-mcp/02_mcp_client.py --http` | `Ctrl+C` |

## ① 자체 LLM (Ollama)

```bash
brew services start ollama       # 켜기 (재부팅해도 자동 시작)
curl localhost:11434/api/version # {"version":"..."} 나오면 OK
ollama list                      # 받은 모델 (qwen2.5:7b 있어야 함)
ollama ps                        # 지금 메모리에 올라간 모델 (비어 있으면 첫 요청이 느림)
ollama run qwen2.5:7b            # 터미널에서 바로 대화 (/bye 로 종료)
```

자세히: [Ollama 가이드](ollama.md)

## ② DB / Redis (Docker)

```bash
open -a Docker                   # Docker Desktop 이 꺼져 있으면
docker compose up -d --wait      # 저장소 루트에서
docker compose ps                # ai-basic-postgres, ai-basic-redis 가 healthy
docker exec -it ai-basic-postgres psql -U ai -d ai_basic   # DB 접속 (\q 로 종료)
```

`docker-credential-desktop` 에러가 나면: `export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"`

## ③ Python 예제 (conda)

```bash
conda activate ai-basic          # 안 되면: ~/miniconda3/bin/conda init zsh 후 터미널 재시작
python 01-llm-api/05_local_llm.py   # 자체 LLM 호출 (Ollama 필요, 키 불필요)
python 01-llm-api/01_basic.py       # Claude 호출 (ANTHROPIC_API_KEY 필요, 비교용)

# activate 없이 한 줄로
~/miniconda3/bin/conda run -n ai-basic python 01-llm-api/05_local_llm.py

# FastAPI 예제 서버 → http://localhost:8000/docs
uvicorn app:app --app-dir 01-llm-api --reload
```

## ③-2 Tool Calling / MCP (02 단계)

```bash
# 툴 호출 (자체 LLM 이 툴을 고름, Ollama 필요)
python 02-tool-calling-mcp/01_tool_loop.py "김민수 고객 주문 배송 상태 알려줘"
python 02-tool-calling-mcp/04_langchain_compare.py "김민수 고객 주문 배송 상태 알려줘"   # 같은 것을 LangChain 으로

# MCP 서버 확인 (LLM 없이 툴 목록 + 호출)
python 02-tool-calling-mcp/02_mcp_client.py                # stdio: 서버를 따로 안 띄워도 됨
python 02-tool-calling-mcp/mcp_server/server.py --http                 # HTTP: 서버 띄우기 (터미널 1)
python 02-tool-calling-mcp/02_mcp_client.py --http         # (터미널 2)

# 우리 앱 + 자체 LLM + MCP
python 02-tool-calling-mcp/03_mcp_local_llm.py "처리 안 된 문의 목록 보여줘"

# Claude Code / Codex 에서 쓰기
claude mcp list                  # support: ... ✔ Connected (처음엔 claude 실행 후 승인 필요)
codex mcp list                   # support 가 보여야 함 (Codex 에서 프로젝트 trust 필요)
```

자세히: [mcp_server](../02-tool-calling-mcp/mcp_server/README.md)

## ③-3 임베딩 / 벡터 DB (03 단계)

```bash
ollama pull bge-m3                                   # 처음 한 번
docker compose up -d --wait                          # pgvector
python 03-embedding-vectordb/03_pgvector.py          # FAQ 적재 + 검색 + 평가 + 권한 + EXPLAIN
docker exec -it ai-basic-postgres psql -U ai -d ai_basic -c "SELECT count(*) FROM rag.chunks"
```

## ③-4 RAG (04 단계)

```bash
python 04-rag/02_ingest.py                           # 문서 등록 (03 을 다시 돌렸으면 이것도 다시)
python 04-rag/03_rag_answer.py                       # 질문 5개: 답변 + 출처, 권한별, 문서 없음
uvicorn app:app --app-dir 04-rag --port 8001         # API
curl -s localhost:8001/assistant/ask -H 'Content-Type: application/json' \
  -d '{"question":"불량이면 반품 사유 코드는 뭘로 해요?"}' | python3 -m json.tool --no-ensure-ascii
```

## ③-5 운영 (07 단계)

```bash
docker compose -f 07-llmops/docker-compose.ops.yml up -d           # Prometheus :9090, Grafana :3000
uvicorn ops_app:app --app-dir 07-llmops --port 8002                # 계측된 앱
k6 run 07-llmops/loadtest/k6_draft.js                              # 부하
python 07-llmops/chaos_drill.py                                    # 장애 훈련 (Ollama 잠깐 중지)
docker compose -f 07-llmops/docker-compose.ops.yml down
```

## ④ Spring 앱 (09-backend-integration/spring/support-assistant)

```bash
cd 09-backend-integration/spring/support-assistant
./gradlew bootRun                            # 자체 LLM(Ollama) 으로 실행 (기본)
AI_PROVIDER=anthropic ./gradlew bootRun      # Claude 로 비교 (ANTHROPIC_API_KEY 필요)
LOCAL_LLM_MODEL=다른모델 ./gradlew bootRun    # 모델만 바꿔서
```

- 설정은 `application.yml` 기본값 → 루트 `.env` → 환경변수 순으로 덮어쓴다.
- 8080 이 아니라 **8090** (8080 은 다른 로컬 서비스와 겹침).

### API 호출해 보기

```bash
# 문의 목록 / 1건 (샘플 3건: 1 환불, 2 로그인, 3 단체 주문)
curl -s localhost:8090/tickets | python3 -m json.tool
curl -s localhost:8090/tickets/1 | python3 -m json.tool

# 문의 등록
curl -s -X POST localhost:8090/tickets -H 'Content-Type: application/json' \
  -d '{"customerName":"홍길동","title":"배송 문의","content":"주문한 지 5일 됐는데 아직 안 왔어요"}'

# ★ AI 답변 초안 (10~30초 걸림)
curl -s -X POST localhost:8090/assistant/tickets/1/draft | python3 -m json.tool

# 상담원이 검토 후 최종 답변 등록
curl -s -X POST localhost:8090/tickets/1/answer -H 'Content-Type: application/json' \
  -d '{"answer":"환불 접수되었습니다."}'
```

로그에서 볼 줄: `llm provider=local model=qwen2.5:7b in=... out=... finish=stop elapsedMs=...`

## 장애 연습 (운영)

```bash
brew services stop ollama
curl -s -X POST localhost:8090/assistant/tickets/1/draft   # → 503 "AI 서버에 연결할 수 없습니다"
brew services start ollama

LOCAL_LLM_MODEL=no-such-model ./gradlew bootRun           # → 초안 요청 시 502
```

## 다 끄기

```bash
# Spring: 실행한 터미널에서 Ctrl+C  (터미널을 잃어버렸으면)
lsof -ti tcp:8090 | xargs kill

lsof -ti tcp:8765 | xargs kill   # MCP 서버를 HTTP 로 띄웠다면
docker compose down              # 데이터는 유지 (-v 붙이면 데이터 삭제)
brew services stop ollama        # 메모리 확보 (모델은 5분 안 쓰면 자동으로 내려가긴 함)
```

## 자주 막히는 것

| 증상 | 확인 | 해결 |
| --- | --- | --- |
| 초안 요청이 503 | `curl localhost:11434/api/version` | `brew services start ollama` |
| 초안 요청이 502 | `ollama list` | 모델 이름 확인 / `ollama pull` |
| Spring 이 DB 연결 실패 | `docker compose ps` | `docker compose up -d --wait` |
| `Port 8090 already in use` | `lsof -nP -iTCP:8090 -sTCP:LISTEN` | 이전 실행 종료 |
| `command not found: conda` | | `~/miniconda3/bin/conda init zsh` |

더 많은 에러: [setup.md 자주 나는 에러](setup.md#자주-나는-에러)
