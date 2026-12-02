# 환경 설정 & 실행 방법

처음 클론해서 예제를 돌리기까지의 전체 과정. 설치가 끝났으면 매번 쓰는 명령은 [실행 방법 모음](run.md).

## 내 PC 설치 현황 (설치 기록)

> 무엇을 언제 설치했고 어떻게 확인했는지. 새로 설치하거나 버전이 바뀌면 여기를 갱신한다.

| 항목 | 버전 / 값 | 설치 방법 | 확인 명령 | 설치일 |
| --- | --- | --- | --- | --- |
| macOS | 26.3 (M2, 24GB) | - | `sw_vers` | - |
| Homebrew | 7.0 | - | `brew --version` | - |
| Miniconda | conda 24.11 | `brew install --cask miniconda` | `~/miniconda3/bin/conda --version` | 2026-12-01 |
| Python (환경 `ai-basic`) | 3.12 | `conda env create -f environment.yml` | `conda run -n ai-basic python --version` | 2026-12-01 |
| Java | OpenJDK 21 | - | `java -version` | - |
| Docker Desktop | 27.4 | - | `docker --version` | - |
| **Ollama (자체 LLM 서버)** | **0.40.19** | `brew install ollama` + `brew services start ollama` | `curl localhost:11434/api/version` | **2026-12-01** |
| **LLM 모델** | **qwen2.5:7b** (7.6B, Q4_K_M, 4.7GB, Apache 2.0) | `ollama pull qwen2.5:7b` | `ollama list` | **2026-12-01** |
| MCP Python SDK | mcp 2.3 | `requirements.txt` (`conda env update`) | `pip show mcp` | 2026-12-01 |
| LangChain (비교용) | langchain 1.5, langchain-openai 1.8 | `requirements.txt` | `pip show langchain` | 2026-12-01 |
| **임베딩 모델** | **bge-m3** (567M, 1024차원, F16, 1.2GB, MIT) | `ollama pull bge-m3` | `ollama list` | 2026-12-02 |
| PostgreSQL 드라이버 | psycopg 3.3 | `requirements.txt` | `pip show psycopg` | 2026-12-02 |
| PostgreSQL + pgvector | pg17, `localhost:5433` | `docker compose up -d` | `docker compose ps` | 2026-11-30 |
| Redis | `localhost:6379` | `docker compose up -d` | `docker compose ps` | 2026-11-30 |

- 모델 파일 위치: `~/.ollama/models` (약 4.4GB), Ollama 로그: `$(brew --prefix)/var/log/ollama.log`
- 설치하면서 한 일과 실측 결과: [TIL 2026-12-01](til/2026-12-01.md)
- 아직 안 한 것: `conda init zsh` (터미널에서 `conda` 명령 쓰려면), 임베딩 모델 `bge-m3` (03 단계에서)

## 0. Java/Spring 개발자를 위한 비교

Python 은 **컴파일 단계가 없다**. `.py` 파일을 인터프리터가 바로 실행한다.
(내부적으로 `.pyc` 바이트코드를 만들긴 하지만 자동이라 신경 쓸 필요 없음)

| Java / Spring | 이 저장소 (Python) | 역할 |
| --- | --- | --- |
| JDK | Python 3.12 | 실행 환경 |
| Gradle / Maven | `conda` (Miniconda) | 환경 + 의존성 관리 |
| `build.gradle` | `environment.yml` + `requirements.txt` | Python 버전·conda 패키지 / pip 패키지 목록 → [패키지 관리](python-packages.md) |
| `gradle.lockfile` | `requirements.lock.txt` | 정확한 버전 고정 (폐쇄망 반입·운영용) |
| JDK 버전 전환 (sdkman) | `conda activate ai-basic` | 이 프로젝트용 환경으로 전환 |
| `~/.gradle/caches` | `~/miniconda3/envs/ai-basic/` | 설치된 라이브러리 (저장소 밖) |
| `./gradlew bootRun` | `uvicorn ...` | 서버 실행 |
| `java Main` | `python xxx.py` | 단일 파일 실행 |
| `application.yml` 의 secret | `.env` | API 키 등 비밀값 (커밋 안 함) |
| Spring Boot (웹 프레임워크) | FastAPI | REST API |
| 내장 Tomcat | uvicorn | 웹 서버 |

## 1. 사전 설치

```bash
# Python 3.12 이상
python3 --version

# Miniconda (Python 환경 관리자). 설치 안 돼 있으면:
brew install --cask miniconda

# 터미널에서 conda 명령이 안 잡히면 (command not found: conda) 한 번만:
~/miniconda3/bin/conda init zsh     # ~/.zshrc 에 설정 추가 → 터미널 재시작
conda --version
```

- conda 는 **Python 자체 버전까지** 환경별로 관리한다 (venv 는 이미 설치된 Python 을 복사해 쓰는 방식).
- 환경은 저장소 밖(`~/miniconda3/envs/`)에 생긴다 → 저장소에 `.venv` 폴더가 생기지 않는다.

## 2. 프로젝트 설치

```bash
git clone https://github.com/BerkleyLim/ai-basic.git
cd ai-basic

conda env create -f environment.yml   # ai-basic 환경 생성 + 라이브러리 설치
conda activate ai-basic               # 터미널 열 때마다 (프롬프트에 (ai-basic) 표시)
```

- IntelliJ / PyCharm / VS Code 인터프리터: `~/miniconda3/envs/ai-basic/bin/python` 선택.
- 환경 목록: `conda env list`, 환경 삭제: `conda env remove -n ai-basic`.

## 3. 자체 LLM 설치 (Ollama) — 기본

이 저장소의 기본 LLM 은 **내 PC 에서 도는 모델**이다. API 키도 인터넷도 필요 없다 (모델 받을 때만 인터넷).

```bash
brew install ollama
brew services start ollama          # 백그라운드 서비스로 실행 (중지: brew services stop ollama)
ollama pull qwen2.5:7b              # 모델 받기, 약 4.7GB
ollama list                         # 받은 모델 확인

# 동작 확인
curl localhost:11434/api/version
python 01-llm-api/05_local_llm.py   # conda activate ai-basic 한 상태로
```

- Ollama 가 무엇인지, 명령어, 동작 원리, 장애 대응: [Ollama 가이드](ollama.md)
- 앱 설정 기본값이 `http://localhost:11434/v1`, `qwen2.5:7b` 라서 `.env` 없이도 돈다.

## 4. Claude API 키 설정 (선택, 비교용)

Claude 와 품질을 비교할 때만 필요하다. 없어도 자체 LLM 으로 전부 진행할 수 있다.

1. https://console.anthropic.com 에서 회원가입 → **API Keys** → 키 발급 (`sk-ant-...`)
2. 결제 수단 등록 또는 크레딧 충전 (키만 있고 잔액이 없으면 호출 실패)
3. 키를 `.env` 에 저장

```bash
cp .env.example .env
# .env 파일을 열어서
# ANTHROPIC_API_KEY=sk-ant-xxxxx  입력
```

- `.env` 는 `.gitignore` 에 들어 있어서 **절대 커밋되지 않는다**. 공개 저장소라 특히 중요.
- 코드에서는 `python-dotenv` 가 `.env` 를 읽어 환경변수로 올리고, `anthropic.Anthropic()` 이 `ANTHROPIC_API_KEY` 를 자동으로 찾는다.

## 5. 실행

항상 **저장소 루트**에서, `conda activate ai-basic` 한 상태로 실행한다.

```bash
# 단일 스크립트
python 01-llm-api/01_basic.py

# FastAPI 서버 (--reload: 코드 수정 시 자동 재시작, Spring DevTools 같은 것)
uvicorn app:app --app-dir 01-llm-api --reload

# activate 없이 한 줄로
conda run -n ai-basic python 01-llm-api/01_basic.py
```

서버를 띄운 뒤:

- http://localhost:8000/docs → Swagger UI (FastAPI 가 자동 생성)
- 또는 curl:

```bash
curl -X POST localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"안녕"}'
```

## 6. 실습용 DB (03 단계부터)

PostgreSQL(+pgvector) 과 Redis 를 Docker 로 띄운다. 설정은 루트의 `docker-compose.yml`, 초기 SQL 은 `infra/init.sql`.

```bash
docker compose up -d --wait   # 시작 (처음엔 이미지 다운로드로 1~2분)
docker compose ps             # 상태 확인
docker compose down           # 종료 (데이터 유지)
docker compose down -v        # 종료 + 데이터 삭제 (init.sql 다시 실행하고 싶을 때)

# DB 접속
docker exec -it ai-basic-postgres psql -U ai -d ai_basic
```

| 항목 | 값 |
| --- | --- |
| PostgreSQL | `localhost:5433`, user/pw `ai`/`ai`, DB `ai_basic` |
| 스키마 | `support` (앱 데이터), `rag` (문서/청크/벡터) |
| Redis | `localhost:6379` |

DBeaver, DataGrip 같은 기존 DB 툴로도 그대로 접속 가능.

## 7. 라이브러리 추가

> 파일 3개(environment.yml, requirements.txt, requirements.lock.txt)의 차이와 **폐쇄망 반입**: [Python 패키지 관리](python-packages.md)

```bash
# 1. pip 패키지는 requirements.txt 에 한 줄 추가 (conda 패키지는 environment.yml)
# 2. 충돌 먼저 확인 (설치 안 하고 무엇이 바뀌는지만)
pip install -r requirements.txt --dry-run
# 3. 환경에 반영 (environment.yml 이 requirements.txt 를 읽는다)
conda env update -f environment.yml --prune
# 4. requirements.lock.txt 다시 만들기
```

## 8. 문법 검사 (컴파일 대신)

Python 은 컴파일이 없어서 오타가 **실행할 때** 드러난다. 미리 확인하고 싶으면:

```bash
python -m py_compile 01-llm-api/*.py   # 문법 오류만 검사
```

## 자주 나는 에러

| 에러 | 원인 | 해결 |
| --- | --- | --- |
| `Could not resolve authentication method` | API 키 없음 | `.env` 에 `ANTHROPIC_API_KEY` 확인 |
| `401 authentication_error` | 키가 틀림 | 키 재발급 |
| `400 ... credit balance is too low` | 잔액 없음 | 콘솔에서 크레딧 충전 |
| `429 rate_limit_error` | 너무 많이 호출 | 잠시 후 재시도 (SDK 가 자동 재시도 2회) |
| `ModuleNotFoundError: common` | 실행 위치 문제 | 저장소 루트에서 `python 01-llm-api/...` |
| `ModuleNotFoundError: anthropic` | 환경 활성화 안 함 / 설치 안 됨 | `conda activate ai-basic`, 그래도 안 되면 `conda env update -f environment.yml` |
| `command not found: conda` | 셸 초기화 안 됨 | `~/miniconda3/bin/conda init zsh` 후 터미널 재시작 |
| `docker-credential-desktop: executable file not found` | Docker Desktop 헬퍼가 PATH 에 없음 | `~/.zshrc` 에 `export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"` 추가 후 터미널 재시작 |
| `Connection refused` (localhost:11434), Spring 503 | Ollama 가 안 떠 있음 | `brew services start ollama` |
| `model "..." not found`, Spring 502 | 모델 이름 오타 / 안 받음 | `ollama list` 로 확인, `ollama pull 모델명` |
| 첫 호출만 30초 가까이 걸림 | 모델을 메모리에 올리는 중 (정상) | 두 번째부터 빨라짐. [Ollama 가이드](ollama.md#동작-원리--왜-첫-요청만-느린가) |
| `port is already allocated` | 해당 포트를 다른 프로그램이 사용 중 | `lsof -nP -iTCP:포트 -sTCP:LISTEN` 으로 확인 후 compose 포트 변경 |
