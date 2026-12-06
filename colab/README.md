# Colab 노트북 — 00~08 을 GPU 에서 돌리기

> 개발 PC 에 GPU 가 없어서, 00~08 을 **Colab 의 GPU(T4)** 로 돌린다. Colab 노트북 = Jupyter 노트북(`.ipynb`).
> **이 `colab` 폴더를 통째로 Google Drive 에 올린다. 이 폴더가 프로젝트 루트다.** 저장소의 다른 파일은 필요 없다.
> DB(PostgreSQL + pgvector)·LLM(Ollama)은 Colab 런타임 **안에** 설치한다 → 외부 DB·서버·Docker 필요 없음 (설치 때 인터넷만).
> 09 (Spring·Node·Python 백엔드)는 노트북 대상이 아니라 세 언어 프로젝트로 돌린다.

## 노트북

| 단계 | 노트북 | 무엇을 | Colab 안에 설치 |
| --- | --- | --- | --- |
| 00 | [`00-concepts.ipynb`](00-concepts.ipynb) | 개념을 손으로: 토큰, 컨텍스트 4096 넘치면 조용히 잘림, TTFT, JSON 검증, 임베딩, 환각 | Ollama |
| 01 | [`01-llm-api.ipynb`](01-llm-api.ipynb) | 자체 LLM 호출, 지연 흔들림, (선택) Claude 비교 | Ollama |
| 02 | [`02-tool-calling-mcp.ipynb`](02-tool-calling-mcp.ipynb) | 툴 호출 루프, MCP, LangChain 비교, 작은 모델 툴 호출 흔들림 | Ollama |
| 03 | [`03-embedding-vectordb.ipynb`](03-embedding-vectordb.ipynb) | bge-m3 임베딩, pgvector 검색 | Ollama + PostgreSQL |
| 04 | [`04-rag.ipynb`](04-rag.ipynb) | RAG 전체, 한국어 키워드 4가지, **리랭커 실제 비교** (GPU cross-encoder), 문서 점검기 | Ollama + PostgreSQL |
| 05 | [`05-agent.ipynb`](05-agent.ipynb) | 워크플로 vs 에이전트 (3회), 사람 승인 | Ollama + PostgreSQL |
| 06 | [`06-eval-guardrail.ipynb`](06-eval-guardrail.ipynb) | v1 → v3 평가, **같은 평가 3회 (흔들린 문항)**, 인젝션, LLM 채점기 | Ollama + PostgreSQL |
| 07 | [`07-llmops.ipynb`](07-llmops.ipynb) | 지표, **k6 부하 (PC 의 TTFT p95 111s 와 비교)**, 장애 훈련, promtool 알림 테스트, 모델 교체 | + k6 |
| 08 | [`08-integration.ipynb`](08-integration.ipynb) | 통합 서비스 한 벌: 문의별 초안, 권한, 지표 | Ollama + PostgreSQL |

## 쓰는 순서

1. `colab` 폴더를 **통째로** Google Drive 에 올린다 (예: `내 드라이브/colab`)
2. Drive 에서 노트북을 더블클릭 → Colab 으로 열기 → **런타임 → 런타임 유형 변경 → T4 GPU**
3. 위에서부터 차례로 실행 (Shift+Enter)
   - 준비 1: Drive 연결 (처음 한 번 Google 허용 창) → colab 폴더를 찾아 들어가고, 이 노트북이 쓰는 파일이 다 있는지 확인
   - 준비 2: 이 노트북이 실제로 쓰는 파이썬 패키지만 설치 (Colab 기본 패키지 버전은 안 건드림)
   - 준비 3: Ollama·모델·PostgreSQL 설치 (처음 3~5분, 런타임을 새로 열 때마다)
4. 결과(평가 보고서 등)는 **Drive 의 colab 폴더 안**에 바로 남는다. 마지막 셀은 로그까지 zip 으로 받는 것 (선택)
5. 숫자를 옮길 때는 **어느 GPU 에서 쟀는지** 같이 적는다 (PC 숫자와 섞지 않게)

## 폴더 구성 (= Drive 에 올라가는 것)

| 경로 | 내용 | Java 비유 |
| --- | --- | --- |
| `00-concepts.ipynb` ~ `08-integration.ipynb` | 노트북 9개 | |
| `01-llm-api/` ~ `08-integration/` | 노트북이 실행하는 파이썬·샘플 문서·평가셋. 저장소와 **같은 상대 경로** (05·08 이 04·06·02 를 경로로 불러 쓰기 때문). 저장소 파일의 **사본** — 손으로 고치지 않는다 | |
| [`setup.sh`](setup.sh) | Ollama 설치·실행, 모델 받기, PostgreSQL + pgvector(소스 빌드, 포트 5433, `init.sql` 내용 포함), k6. 다시 돌려도 됨 | `docker compose up` 대신 |
| [`nb.py`](nb.py) | 서버 백그라운드 기동(`start`)·종료, API 호출(`api`), SSE 스트림 + TTFT(`stream`), 브라우저로 보기(`show`), 결과 zip | 테스트용 `RestTemplate` + `@SpringBootTest` 기동 |
| [`rerank_server.py`](rerank_server.py) | GPU cross-encoder 리랭커를 Jina 형식 `/v1/rerank` 로 (TEI·vLLM 대역) | 같은 인터페이스의 다른 구현체 |
| [`build_notebooks.py`](build_notebooks.py) | (내 PC 에서만) 저장소 → 사본 복사 + 노트북 생성. 저장소 코드를 고치면 `python colab/build_notebooks.py`, 사본이 같은지 검사는 `--check` | 코드 생성기 |

## 띄운 서버를 브라우저로 보기

Colab 런타임 안의 서버(`localhost:8001` 등)는 Colab 이 **https 주소로 대신 열어 준다** (포트 프록시). ngrok 같은 외부 터널은 필요 없다.

```python
show(8001, "/docs")      # 주소 출력 + "새 창으로 열기" 링크 → Swagger UI
show(8002, "/metrics")   # 지표 원문
```

| 노트북 | 서버 | 볼 것 |
| --- | --- | --- |
| 04 | RAG API `:8001`, 리랭커 `:8094` | `/docs` |
| 07 | 계측된 앱 `:8002` | `/docs`, `/metrics` |
| 08 | 통합 서비스 `:8010` | `/docs` (X-Roles 헤더 바꿔 보기), `/metrics` |

- 노트북을 연 **같은 브라우저·같은 구글 계정**에서만 열린다. 남에게 보내도 안 열리고, 런타임이 꺼지면 주소도 끝난다.
- 서버는 `stop(...)` 셀을 돌리기 전까지 떠 있다 (04 는 보기 셀 다음에 끄는 셀이 따로 있다).

## 원칙

- colab 안 사본은 생성기가 저장소에서 **그대로** 복사한다 (손으로 옮기지 않음). `--check` 로 저장소와 같은지 확인.
- 세션을 다시 시작해도 되게: 모든 명령 셀이 맨 앞에서 colab 폴더로 다시 들어가고, 도우미도 다시 import 한다.
- 포트·계정·DB 이름을 내 PC 와 같게 (PostgreSQL 5433, ai/ai, ai_basic, Ollama 11434) → 코드 기본값을 바꾸지 않는다.
- Ollama 는 `OLLAMA_CONTEXT_LENGTH=4096` 으로 띄운다. 내 PC 측정과 같은 조건 (Ollama 는 버전·VRAM 에 따라 기본값이 다르다).
- **키를 노트북에 붙여 넣지 않는다.** Claude 비교(01)는 Colab 🔑 보안 비밀 `ANTHROPIC_API_KEY` 가 있을 때만.
- Colab 은 인터넷이 되는 환경이다. 폐쇄망 반입 절차는 [Ollama 가이드](https://github.com/BerkleyLim/ai-basic/blob/main/docs/ollama.md)·[Python 패키지](https://github.com/BerkleyLim/ai-basic/blob/main/docs/python-packages.md) 를 따로 본다.

## 실제 Colab 에서 고친 것 (2026-12-06)

| 증상 | 원인 | 고침 |
| --- | --- | --- |
| pip 설치에서 `google-adk ... opentelemetry-api ... incompatible` | 저장소 `requirements.txt` 를 통째로 설치 → `fastapi>=0.165` 가 `opentelemetry-api>=1.44` 를 끌어와 Colab 기본 `google-adk`(≤1.42.1)와 충돌 | 노트북마다 **실제 import 하는 패키지만** 설치 (생성기가 코드에서 자동 추출), fastapi 는 버전 고정 없이 Colab 것 그대로. Python 3.13 + google-adk 2.7.1 컨테이너로 재현: 예전 방식 충돌 3줄 → 새 방식 9개 노트북 모두 0 |
| `%%writefile colab/setup.sh` → `FileNotFoundError` | pip 가 기본 패키지를 바꾸면 Colab 이 세션 재시작 → 현재 폴더가 `/content` 로 돌아감 | (이후 방식 변경) 노트북 안에 파일을 쓰지 않고 **Drive 의 colab 폴더에 있는 파일**을 쓴다. 명령 셀마다 colab 폴더로 다시 들어간다 |
| 노트북 안에 코드를 통째로 넣은 방식 | 사용자 목표는 "colab 폴더를 Drive 에 올려 돌리기" | colab 폴더 = 루트. 필요한 파일을 저장소와 같은 경로로 colab 안에 복사 (사본 54개), 노트북은 Drive 연결 → 폴더로 들어가 실행 |
| GPU 확인 셀 | `!nvidia-smi ... \|\| echo` 셸 명령 | 파이썬으로: `GPU: Tesla T4, ...` 또는 "GPU 없음 → 런타임 유형 변경" 한 줄 |

## 확인한 것 (2026-12-06, 이 PC 에서)

- **Drive 흉내 검사**: colab 폴더만 임시 폴더(`MyDrive/colab`)에 복사 → 노트북마다 필요 파일 존재, 모든 명령 셀이 colab 폴더로 들어가는지, `!python`·`uvicorn`·`bash setup.sh` 대상이 있는지, 실행 시 import·파일 오류가 없는지 (LLM·DB 는 일부러 닿지 않게) → 9개 모두 문제 0
- 노트북 9개 코드 셀 98개: IPython 변환(`!`, `%`) 후 파이썬 문법 컴파일 통과
- `nb.py`: 가짜 SSE 서버로 여러 줄 data 이어 붙이기·한글·400 Problem Details·기동 실패 감지·종료 확인
- `setup.sh`: Ubuntu 22.04 컨테이너(amd64, Colab 과 같은 기반)에서 `pg k6 node` 통과 — PostgreSQL 14 + pgvector 0.8.0 (소스 빌드), `support`·`rag` 스키마, 벡터 거리·`pg_trgm` 동작, k6 v2.4.0, Node 22.23. 두 번째 실행 10초 (이미 된 것 건너뜀). 첫 실행 18분은 이 Mac 의 amd64 **에뮬레이션** 탓 (Colab 은 네이티브라 2~3분 예상). Ollama·JDK 는 이 PC 에서 안 받음 (용량)
- **Colab 에서 실제로는 아직 안 돌려 봤다.** 처음 돌릴 때 깨지는 셀이 있으면 고쳐서 이 표에 남긴다
