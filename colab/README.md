# Colab 노트북 — 00~08 을 GPU 에서 돌리기

> 개발 PC 에서 오래 걸리는 측정(평가 반복, 부하, 리랭커, 모델 교체)을 **Colab 의 무료 GPU(T4)** 에서 돌린다.
> **노트북 하나만 Colab 에 올려도 돈다 (자립형).** 저장소를 받지 않는다. 필요한 코드·문서·평가셋이 노트북 안 `%%writefile` 셀에 들어 있다.
> DB(PostgreSQL + pgvector)·LLM(Ollama)도 Colab 런타임 **안에** 설치한다 → 외부 DB·서버 필요 없음 (설치 때 인터넷만).
> 09 (Spring·Node·Python 백엔드)는 노트북 대상이 아니라 세 언어 프로젝트로 돌린다.
> Colab 노트북 = Jupyter 노트북(`.ipynb`). 같은 파일을 내 PC 의 Jupyter 에서도 열 수 있다 (준비 셀은 우분투·root 기준).

## 노트북

| 단계 | 노트북 | 무엇을 | 준비 |
| --- | --- | --- | --- |
| 00 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/00-concepts.ipynb) | 개념을 손으로: 토큰, 컨텍스트 4096 넘치면 조용히 잘림, TTFT, JSON 검증, 임베딩, 환각 | Ollama |
| 01 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/01-llm-api.ipynb) | 자체 LLM 호출, 지연 흔들림, (선택) Claude 비교 | Ollama |
| 02 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/02-tool-calling-mcp.ipynb) | 툴 호출 루프, MCP, LangChain 비교, 작은 모델 툴 호출 흔들림 | Ollama |
| 03 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/03-embedding-vectordb.ipynb) | bge-m3 임베딩, pgvector 검색 | Ollama + PostgreSQL |
| 04 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/04-rag.ipynb) | RAG 전체, 한국어 키워드 4가지, **리랭커 실제 비교** (GPU cross-encoder), 문서 점검기 | Ollama + PostgreSQL |
| 05 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/05-agent.ipynb) | 워크플로 vs 에이전트 (3회), 사람 승인 | Ollama + PostgreSQL |
| 06 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/06-eval-guardrail.ipynb) | v1 → v3 평가, **같은 평가 3회 (흔들린 문항)**, 인젝션, LLM 채점기 | Ollama + PostgreSQL |
| 07 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/07-llmops.ipynb) | 지표, **k6 부하 (PC 의 TTFT p95 111s 와 비교)**, 장애 훈련, promtool 알림 테스트, 모델 교체 | + k6 |
| 08 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BerkleyLim/ai-basic/blob/main/colab/08-integration.ipynb) | 통합 서비스 한 벌: 문의별 초안, 권한, 지표 | Ollama + PostgreSQL |

## 쓰는 순서

1. 위 버튼으로 연다 → **런타임 → 런타임 유형 변경 → T4 GPU**
2. 위에서부터 셀을 차례로 실행 (Shift+Enter). 준비 셀들이 패키지·Ollama·모델·PostgreSQL 을 깔고, "코드 파일" 셀들이 저장소와 같은 경로에 파일을 만든다 (3~5분)
3. 마지막 셀이 결과(보고서·로그)를 zip 으로 내려받는다. **런타임을 끄면 다 사라진다**
4. 숫자는 TIL·단계 README 에 옮긴다. **어느 GPU 에서 쟀는지** 같이 적는다 (PC 숫자와 섞지 않게)

## 구성

| 파일 | 내용 | Java 비유 |
| --- | --- | --- |
| [`setup.sh`](setup.sh) | Ollama 설치·실행, 모델 받기, PostgreSQL + pgvector(소스 빌드, 포트 5433, `init.sql` 내용 포함), k6. 다시 돌려도 됨. 노트북에 통째로 들어간다 | `docker compose up` 대신 |
| [`nb.py`](nb.py) | 서버 백그라운드 기동(`start`)·종료, API 호출(`api`), SSE 스트림 + TTFT(`stream`), 결과 내려받기 | 테스트용 `RestTemplate` + `@SpringBootTest` 기동 |
| [`rerank_server.py`](rerank_server.py) | GPU cross-encoder 리랭커를 Jina 형식 `/v1/rerank` 로 (TEI·vLLM 대역) | 같은 인터페이스의 다른 구현체 |
| [`build_notebooks.py`](build_notebooks.py) | 노트북 9개 생성기. 저장소 파일을 읽어 노트북에 넣는다. **저장소 코드를 고치면 다시 돌린다**: `python colab/build_notebooks.py` | 코드 생성기 |

## 원칙

- 노트북에 넣는 코드는 생성기가 저장소에서 **그대로** 읽어 넣는다 (손으로 옮기지 않음). 저장소와 같은 경로에 파일을 만들어서 단계끼리 불러 쓰는 구조(05·08 → 04·06·02)도 그대로 돈다.
- 포트·계정·DB 이름을 내 PC 와 같게 (PostgreSQL 5433, ai/ai, ai_basic, Ollama 11434) → 코드 기본값을 바꾸지 않는다.
- Ollama 는 `OLLAMA_CONTEXT_LENGTH=4096` 으로 띄운다. 내 PC 측정과 같은 조건 (Ollama 는 버전·VRAM 에 따라 기본값이 다르다).
- **키를 노트북에 붙여 넣지 않는다.** Claude 비교(01)는 Colab 🔑 보안 비밀 `ANTHROPIC_API_KEY` 가 있을 때만.
- Colab 은 인터넷이 되는 환경이다. 폐쇄망 반입 절차는 [Ollama 가이드](../docs/ollama.md)·[Python 패키지](../docs/python-packages.md) 를 따로 본다.

## 실제 Colab 에서 고친 것 (2026-12-06)

| 증상 | 원인 | 고침 |
| --- | --- | --- |
| pip 설치에서 `google-adk ... opentelemetry-api ... incompatible` | 저장소 `requirements.txt` 를 통째로 설치 → `fastapi>=0.165` 가 `opentelemetry-api>=1.44` 를 끌어와 Colab 기본 `google-adk`(≤1.42.1)와 충돌 | 노트북마다 **실제 import 하는 패키지만** 설치 (생성기가 코드에서 자동 추출), fastapi 는 버전 고정 없이 Colab 것 그대로. Python 3.13 + google-adk 2.7.1 컨테이너로 재현: 예전 방식 충돌 3줄 → 새 방식 9개 노트북 모두 0 |
| `%%writefile colab/setup.sh` → `FileNotFoundError` | pip 가 기본 패키지를 바꾸면 Colab 이 세션 재시작 → 현재 폴더가 `/content` 로 돌아감 | 파일은 **절대 경로**(`/content/ai-basic/...`)로, 폴더는 첫 셀이 한 번에, 명령 셀은 맨 앞에서 작업 폴더로 다시 들어가고 도우미도 다시 import |
| GPU 확인 셀 | `!nvidia-smi ... \|\| echo` 셸 명령 | 파이썬으로: `GPU: Tesla T4, ...` 또는 "GPU 없음 → 런타임 유형 변경" 한 줄 |

## 확인한 것 (2026-12-05, 이 PC 에서)

- **자립형 검사**: 노트북마다 빈 폴더에서 `%%writefile` 셀만으로 파일을 만들고, 노트북의 `!python` 명령을 전부 실행 (LLM·DB 는 일부러 닿지 않게) → 파일 누락·import 오류 0건. 명령에 나오는 경로가 모두 노트북 안에서 만들어지는지, 저장소를 받는 셀이 없는지도 확인
- 노트북 9개 코드 셀 115개: IPython 변환(`!`, `%`) 후 파이썬 문법 컴파일 통과
- `nb.py`: 가짜 SSE 서버로 여러 줄 data 이어 붙이기·한글·400 Problem Details·기동 실패 감지·종료 확인
- `setup.sh`: Ubuntu 22.04 컨테이너(amd64, Colab 과 같은 기반)에서 `pg k6 node` 통과 — PostgreSQL 14 + pgvector 0.8.0 (소스 빌드), `support`·`rag` 스키마, 벡터 거리·`pg_trgm` 동작, k6 v2.4.0, Node 22.23. 두 번째 실행 10초 (이미 된 것 건너뜀). 첫 실행 18분은 이 Mac 의 amd64 **에뮬레이션** 탓 (Colab 은 네이티브라 2~3분 예상). Ollama·JDK 는 이 PC 에서 안 받음 (용량)
- **Colab 에서 실제로는 아직 안 돌려 봤다.** 처음 돌릴 때 깨지는 셀이 있으면 고쳐서 이 표에 남긴다
