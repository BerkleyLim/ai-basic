# 환경 설정 & 실행 방법

처음 클론해서 예제를 돌리기까지의 전체 과정.

## 0. Java/Spring 개발자를 위한 비교

Python 은 **컴파일 단계가 없다**. `.py` 파일을 인터프리터가 바로 실행한다.
(내부적으로 `.pyc` 바이트코드를 만들긴 하지만 자동이라 신경 쓸 필요 없음)

| Java / Spring | 이 저장소 (Python) | 역할 |
| --- | --- | --- |
| JDK | Python 3.12 | 실행 환경 |
| Gradle / Maven | `uv` | 의존성 관리 + 실행 |
| `build.gradle` | `pyproject.toml` | 의존성 선언 |
| `gradle.lockfile` | `uv.lock` | 정확한 버전 고정 |
| `~/.gradle/caches` (프로젝트별) | `.venv/` | 설치된 라이브러리 (커밋 안 함) |
| `./gradlew bootRun` | `uv run uvicorn ...` | 서버 실행 |
| `java Main` | `uv run python xxx.py` | 단일 파일 실행 |
| `application.yml` 의 secret | `.env` | API 키 등 비밀값 (커밋 안 함) |
| Spring Boot (웹 프레임워크) | FastAPI | REST API |
| 내장 Tomcat | uvicorn | 웹 서버 |

## 1. 사전 설치

```bash
# Python 3.12 이상
python3 --version

# uv (Python 패키지 매니저, Gradle 같은 것)
brew install uv
uv --version
```

## 2. 프로젝트 설치

```bash
git clone https://github.com/BerkleyLim/ai-basic.git
cd ai-basic

uv sync     # .venv 생성 + pyproject.toml / uv.lock 기준으로 라이브러리 설치
```

`uv sync` 한 번이면 끝. 가상환경(`.venv`)을 직접 activate 할 필요 없이 `uv run` 이 알아서 사용한다.

## 3. API 키 설정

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

## 4. 실행

항상 **저장소 루트**에서 실행한다.

```bash
# 단일 스크립트
uv run python 01-llm-api/01_basic.py

# FastAPI 서버 (--reload: 코드 수정 시 자동 재시작, Spring DevTools 같은 것)
uv run uvicorn app:app --app-dir 01-llm-api --reload
```

서버를 띄운 뒤:

- http://localhost:8000/docs → Swagger UI (FastAPI 가 자동 생성)
- 또는 curl:

```bash
curl -X POST localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"안녕"}'
```

## 5. 실습용 DB (03 단계부터)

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
| PostgreSQL | `localhost:5432`, user/pw `ai`/`ai`, DB `ai_basic` |
| 스키마 | `support` (앱 데이터), `rag` (문서/청크/벡터) |
| Redis | `localhost:6379` |

DBeaver, DataGrip 같은 기존 DB 툴로도 그대로 접속 가능.

## 6. 라이브러리 추가

```bash
uv add 패키지명          # pyproject.toml + uv.lock 자동 갱신
uv add --dev pytest      # 개발용 의존성
uv remove 패키지명
```

## 7. 문법 검사 (컴파일 대신)

Python 은 컴파일이 없어서 오타가 **실행할 때** 드러난다. 미리 확인하고 싶으면:

```bash
uv run python -m py_compile 01-llm-api/*.py   # 문법 오류만 검사
```

## 자주 나는 에러

| 에러 | 원인 | 해결 |
| --- | --- | --- |
| `Could not resolve authentication method` | API 키 없음 | `.env` 에 `ANTHROPIC_API_KEY` 확인 |
| `401 authentication_error` | 키가 틀림 | 키 재발급 |
| `400 ... credit balance is too low` | 잔액 없음 | 콘솔에서 크레딧 충전 |
| `429 rate_limit_error` | 너무 많이 호출 | 잠시 후 재시도 (SDK 가 자동 재시도 2회) |
| `ModuleNotFoundError: common` | 실행 위치 문제 | 저장소 루트에서 `uv run python 01-llm-api/...` |
| `ModuleNotFoundError: anthropic` | 설치 안 됨 | `uv sync` |
| `docker-credential-desktop: executable file not found` | Docker Desktop 헬퍼가 PATH 에 없음 | `~/.zshrc` 에 `export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"` 추가 후 터미널 재시작 |
| `port is already allocated` (5432) | 로컬에 PostgreSQL 이 이미 실행 중 | 로컬 PG 중지 또는 compose 의 포트를 `"5433:5432"` 로 변경 |
