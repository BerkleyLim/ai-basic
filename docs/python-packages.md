# Python 패키지 관리 — requirements.txt, environment.yml, lock, 폐쇄망 반입

> 목표: 이 저장소의 패키지 파일 3개가 각각 무엇인지 알고, **인터넷이 없는 서버에 똑같은 환경을 옮길 수 있다.**
> 관련: [환경 설정](setup.md), [Ollama 가이드의 폐쇄망 반입](ollama.md#폐쇄망에서는-공공기관-환경)

## 기초: Python 패키지는 어떻게 설치되나

| Python | Java / Gradle 로 치면 | 설명 |
| --- | --- | --- |
| PyPI (pypi.org) | Maven Central | 공개 패키지 저장소 |
| `pip` | Gradle 의 의존성 다운로드 | PyPI 에서 받아 설치하는 기본 도구 |
| 패키지 파일 `.whl` (휠) | `.jar` | 미리 빌드된 설치 파일. 폐쇄망 반입의 단위 |
| `requirements.txt` | `dependencies { }` 블록 | "이 패키지들이 필요하다" 목록. pip 표준 |
| conda / `environment.yml` | sdkman + Gradle | **Python 버전까지** 관리. numpy 같은 과학 패키지를 미리 빌드된 형태로 줌 |
| 가상환경 (conda env, venv) | 프로젝트별 JDK + `~/.gradle` 분리 | 프로젝트마다 패키지를 따로 둔다 |
| lock 파일 | `gradle.lockfile` | 하위 의존성까지 **정확한 버전**을 고정 |
| `pyproject.toml` + `uv.lock` | `build.gradle.kts` + lockfile | 요즘 새 프로젝트의 표준. 라이브러리 배포용으로도 씀 |

**requirements.txt 는 요즘도 쓰나?** 쓴다. pip 의 기본 형식이라 Docker 이미지, conda 없는 운영 서버, 폐쇄망 반입에서 아직 제일 흔하다. 새로 시작하는 앱은 `pyproject.toml` + `uv` 로 가는 추세지만, 공공기관 운영 환경에서는 `requirements.txt` + 휠 파일 반입을 더 자주 만난다.

### `>=` 와 `==` 의 차이

```
openai>=2.0        # 2.0 이상이면 아무거나 → 오늘 설치와 한 달 뒤 설치가 다를 수 있다 (개발용)
openai==3.61.0     # 정확히 이 버전 → 언제 어디서 설치해도 같다 (운영 · 반입용)
```

`requirements.txt` 에 직접 적은 건 6개 남짓이지만, 그 패키지들이 또 다른 패키지를 끌어온다 (하위 의존성). 그래서 실제 설치되는 건 **69개**다. lock 파일은 이 69개 전부를 `==` 로 적은 것이다.

## 이 저장소의 구성 (파일 3개)

```mermaid
flowchart LR
    ENV["environment.yml<br/>(conda)<br/>python=3.12, numpy, pandas ..."] -- "pip: -r" --> REQ["requirements.txt<br/>pip 패키지 목록<br/>(>= 범위, 사람이 관리)"]
    REQ -- "풀어서 고정" --> LOCK["requirements.lock.txt<br/>전체 69개 == 고정<br/>(자동 생성)"]
    ENV --> PC["내 Mac 개발 환경<br/>conda env ai-basic"]
    REQ --> DOCKER["Docker / conda 없는 서버"]
    LOCK --> AIRGAP["폐쇄망 반입<br/>(휠 파일 묶음)"]
```

| 파일 | 누가 고치나 | 쓰는 곳 |
| --- | --- | --- |
| [`environment.yml`](../environment.yml) | 사람 | 내 PC: Python 버전, conda 패키지(numpy 등), 그리고 `requirements.txt` 를 불러옴 |
| [`requirements.txt`](../requirements.txt) | 사람 | **pip 패키지 목록의 원본** (여기 한 곳에만 적는다) |
| [`requirements.lock.txt`](../requirements.lock.txt) | 자동 생성 | 폐쇄망 반입, Docker, 운영 서버 (정확히 같은 버전) |

## 자주 하는 일

### 패키지 추가

```bash
# 1. requirements.txt 에 한 줄 추가 (이유 주석도)
# 2. 충돌 먼저 확인 — 설치는 안 하고 무엇이 바뀌는지만 본다
pip install -r requirements.txt --dry-run
#    "would install mcp-1.30.0" 처럼 이미 쓰는 패키지 버전이 바뀌면 멈추고 판단 (실제 사례: langchain-mcp-adapters)
# 3. 내 환경에 반영
conda env update -f environment.yml --prune
# 4. lock 다시 만들기 (아래)
```

> `--prune` 은 파일에 없는 패키지를 **지운다.** 다른 사람이 손으로 설치한 패키지도 지워지니, 같은 환경을 여럿이 쓰면 먼저 알린다.

### lock 다시 만들기

```bash
conda activate ai-basic
# requirements.txt 를 풀었을 때 설치될 전체 목록을 계산 (실제 설치 안 함)
pip install -r requirements.txt --dry-run --ignore-installed --report /tmp/report.json -q
# report 의 패키지 이름 + 현재 환경에 설치된 버전으로 requirements.lock.txt 작성
```

(2026-12-01 에 이 방법으로 69개를 만들었다. 지금 환경에서 **예제가 실제로 돌아간 버전**을 적는 게 원칙.)

다른 방법과 비교:

| 방법 | 장점 | 주의 |
| --- | --- | --- |
| 위 방법 (`--dry-run --report`) | requirements.txt 에 딸린 것만 정확히 | 명령이 조금 길다 |
| `pip freeze > requirements.lock.txt` | 가장 간단 | 환경에 있는 **모든** 패키지가 들어간다. conda 로 깐 패키지는 `@ file:///...` 같은 내 PC 경로로 찍혀서 다른 곳에서 안 깔린다 → 정리 필요 |
| `pip-compile` (pip-tools), `uv pip compile` | 업계에서 많이 씀, 해시까지 생성 | 도구를 하나 더 설치해야 함 |

### conda 없는 곳에서 설치

```bash
python3.12 -m venv .venv && source .venv/bin/activate     # Python 표준 가상환경
pip install -r requirements.lock.txt                       # 운영은 lock 으로
```

## 폐쇄망 반입 (공공기관 환경)

인터넷이 없는 서버에서는 `pip install` 이 PyPI 에 접속을 못 한다. **인터넷 되는 PC 에서 휠 파일을 미리 받아서** 들고 간다.

```mermaid
sequenceDiagram
    participant PC as 인터넷 PC (반출 준비)
    participant M as 반입 매체 / 내부 저장소
    participant S as 폐쇄망 서버
    PC->>PC: pip download -r requirements.lock.txt<br/>(서버와 같은 OS·CPU·Python 버전 지정)
    PC->>PC: 해시 목록 작성 (sha256sum)
    PC->>M: wheels/ 폴더 + lock + 해시 반출 (보안 검사)
    M->>S: 반입
    S->>S: 해시 확인
    S->>S: pip install --no-index --find-links wheels/ -r requirements.lock.txt
```

```bash
# ── 1. 인터넷 되는 PC ───────────────────────────────
# 서버가 Linux x86_64 + Python 3.12 라면 (내 Mac 과 달라도 받을 수 있다)
pip download -r requirements.lock.txt -d wheels/ \
  --platform manylinux2014_x86_64 --python-version 3.12 \
  --implementation cp --only-binary=:all:
shasum -a 256 wheels/* > wheels.sha256      # 위·변조 확인용

# ── 2. 폐쇄망 서버 ───────────────────────────────────
shasum -a 256 -c wheels.sha256              # 반입 중 바뀌지 않았는지
python3.12 -m venv /opt/support-ai/venv && source /opt/support-ai/venv/bin/activate
pip install --no-index --find-links wheels/ -r requirements.lock.txt   # 인터넷 안 씀
```

| 주의 | 이유 |
| --- | --- |
| **서버와 같은 OS·CPU·Python 버전**으로 받기 | 휠은 플랫폼별로 다르다. Mac(arm64)에서 그냥 받은 휠은 Linux 서버에 안 깔린다 |
| `--only-binary=:all:` | 소스 패키지는 서버에서 컴파일이 필요한데 폐쇄망엔 컴파일러·헤더가 없을 수 있다 |
| lock 파일로 받기 | `>=` 목록으로 받으면 받는 날마다 버전이 달라져 테스트한 것과 다른 걸 반입하게 된다 |
| 해시 기록 | 반입 절차에서 무결성 증빙. 보안 점검 산출물로 낸다 |
| 내부 저장소가 있으면 | 사내 PyPI 미러(Nexus, Artifactory 등)에 올리고 `pip install --index-url http://내부주소/simple ...` — Maven 사내 저장소와 같은 방식 |
| 패키지 수 줄이기 | 반입·보안 검토 대상이 패키지 수만큼 는다. LangChain 처럼 의존성이 많은 건 꼭 필요한지 먼저 판단 ([LangChain 문서](langchain.md)) |

### conda 패키지(numpy, pandas, scikit-learn, matplotlib, pillow, ipykernel)는?

`environment.yml` 의 conda 쪽 패키지도 반입 대상이다. 두 가지 방법:

| 방법 | 어떻게 | 언제 |
| --- | --- | --- |
| (a) **conda-pack** | 서버와 같은 OS(Linux x86_64) 에서 환경을 만들고 `conda pack -n ai-basic -o ai-basic.tar.gz` → 반입 → `tar -xzf` 후 `bin/conda-unpack` | 서버에서도 conda 환경을 그대로 쓸 때. 파일 하나라 반입이 단순 |
| (b) **pip 휠로 통일** | numpy 등도 PyPI 에 manylinux 휠이 있다 → 반입용 목록에 넣어 위 `pip download` 로 같이 받기 | 서버는 venv + pip 만 쓸 때. 운영 서버엔 보통 이쪽이 단순 |

> Mac 에서 만든 conda 환경을 conda-pack 으로 묶어 Linux 서버에 가져가면 **안 돈다** (OS·CPU 가 다름). 같은 OS 의 PC 나 컨테이너(`docker run --platform linux/amd64 ...`)에서 만든다.

### 반입 전 점검 (산출물로 남길 것)

| 점검 | 방법 | 비고 |
| --- | --- | --- |
| 무결성 | 휠마다 sha256 (`shasum -a 256 wheels/*` 또는 `pip hash`) | 반입 후 서버에서 같은 명령으로 대조 |
| 버전 기록 | lock 파일 자체 + 반입일 + 반입자 | 변경 관리 대장 |
| 라이선스 | 패키지별 라이선스 확인 (`pip show 패키지` 의 License, 또는 `pip-licenses`) | 상용·공공 사용 가능 여부. 모델 라이선스도 같이 ([Ollama](ollama.md)) |
| 취약점 | `pip-audit -r requirements.lock.txt` | 취약점 DB 를 인터넷에서 받는다 → **반입 전 인터넷 PC 에서** 돌린다. 폐쇄망 안에서 하려면 DB 를 따로 반입해야 함 |
| 충돌 | `pip install --dry-run` | 실제 사례: `langchain-mcp-adapters` 가 mcp 2.x 를 1.x 로 내리려 함 ([LangChain 문서](langchain.md#운영-관점에서-주의할-것-이번에-직접-겪은-것)) |

### 반입 후 검증

```bash
python -c "import numpy, pandas, sklearn, openai, mcp, fastapi; print('import OK')"
pip check                                                  # 의존성이 서로 맞는지
python 02-tool-calling-mcp/02_mcp_client.py                 # MCP (LLM 없이)
python 01-llm-api/05_local_llm.py                           # 자체 LLM 연결 (사내 vLLM 주소로 LOCAL_LLM_BASE_URL 설정)
```

> 모델 파일(GGUF/safetensors), Docker 이미지도 같은 원리로 반입한다 → [Ollama 가이드](ollama.md#폐쇄망에서는-공공기관-환경), 07 운영 단계.

## 자주 막히는 것

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `ModuleNotFoundError` | 다른 환경의 python 으로 실행 | `conda activate ai-basic`, `which python` 확인 |
| 설치했는데 다른 패키지 버전이 내려감 | 의존성 충돌 (예: `mcp<2` 요구) | 먼저 `--dry-run` 으로 확인 |
| 폐쇄망에서 `Could not find a version that satisfies` | 휠이 없거나 플랫폼이 다름 | `--platform`, `--python-version` 맞춰 다시 받기 |
| 폐쇄망에서 빌드 에러 (`gcc`, `Python.h`) | 소스 패키지를 받아 옴 | `--only-binary=:all:` 로 휠만 |
| 어제 되던 게 오늘 안 됨 | `>=` 로 설치해서 새 버전이 들어옴 | lock 으로 설치 |
