# Ollama 가이드 — 내 PC 에서 LLM 서버 띄우기

> 목표: Ollama 가 **무엇이고, 어떻게 돌아가고, 운영자는 어디를 봐야 하는지** 안다.
> 관련: [자체 LLM 문서](self-hosted-llm.md), Python [`01-llm-api/05_local_llm.py`](../01-llm-api/05_local_llm.py), Spring [step01b](../09-backend-integration/spring/support-assistant/steps/step01b-llm-provider.md)

> **이 PC 설치 기록**: Ollama 0.40.19 + `qwen2.5:7b` (2026-12-01). 전체 설치 현황은 [setup.md](setup.md#내-pc-설치-현황-설치-기록), 그날 기록은 [TIL 2026-12-01](til/2026-12-01.md).

## 한 줄 요약

**Ollama = LLM 모델 파일을 받아서 HTTP API 서버로 띄워 주는 프로그램.**

| Ollama 에서 | Java / 인프라로 치면 |
| --- | --- |
| Ollama 자체 | **Tomcat** 같은 서버 프로그램 (모델을 올려서 요청을 받는다) |
| 모델 (`qwen2.5:7b`) | Tomcat 에 올리는 **WAR 파일**. 서버와 모델은 별개 |
| `ollama pull` | `docker pull`. 모델 저장소에서 받아 로컬에 저장 |
| `name:tag` (`qwen2.5:7b`) | Docker 이미지 `이름:태그` 와 같은 규칙 |
| `localhost:11434` | 서버 포트 (Tomcat 의 8080 같은 것) |
| `/v1/chat/completions` | 서버가 제공하는 REST API |
| Modelfile | `Dockerfile`. 기존 모델 + 설정(system 프롬프트 등)으로 새 모델 만들기 |

```mermaid
flowchart LR
    subgraph PC["내 Mac"]
        APP["Python / Spring 앱"] -- "HTTP :11434" --> OL["Ollama 서버<br/>(백그라운드 프로세스)"]
        OL -- "요청 오면 메모리에 올림" --> M["모델 파일<br/>~/.ollama/models"]
        OL --> GPU["Apple GPU (Metal)"]
    end
    REG["Ollama 모델 저장소<br/>(인터넷)"] -. "ollama pull (처음 한 번)" .-> M
```

- 모델을 받은 뒤에는 **인터넷이 없어도** 돈다. 질문과 답이 PC 밖으로 나가지 않는다.
- 내부적으로는 `llama.cpp` 라는 추론 엔진을 쓴다. 모델 형식은 **GGUF** (양자화된 모델 파일 형식).

## 왜 Ollama 인가 (vLLM 과의 관계)

| | Ollama | vLLM |
| --- | --- | --- |
| 어디서 | **개발 PC**, 데모 | **운영 GPU 서버** |
| 강점 | 설치 한 줄, Mac GPU 지원, 모델 관리 쉬움 | 동시 요청 처리(배칭), 처리량 |
| 약점 | 동시 사용자 많으면 느려짐 | NVIDIA GPU 필요, 설정 많음 |
| API | 자체 API + **OpenAI 호환** | **OpenAI 호환** |

→ 앱은 OpenAI 호환 API 로만 부르니까 **개발은 Ollama, 운영은 vLLM** 으로 URL 만 바꾼다. (JDBC 드라이버 교체와 같다)

## 설치와 실행 (Mac)

```bash
brew install ollama

# 실행 방법 둘 중 하나
brew services start ollama     # 백그라운드 서비스 (재부팅해도 자동 시작) ← 이 저장소는 이 방식
ollama serve                   # 터미널에서 직접 (Ctrl+C 로 종료, 로그가 바로 보임)

# 확인
curl localhost:11434/api/version        # {"version":"..."} 나오면 서버 OK
brew services list | grep ollama        # started 인지
```

중지: `brew services stop ollama`

> `brew services` = Linux 의 `systemctl start/stop` 같은 것. 운영 서버에서는 systemd 서비스나 Docker 컨테이너로 띄운다.

## 자주 쓰는 명령

| 명령 | 하는 일 | 비유 |
| --- | --- | --- |
| `ollama pull qwen2.5:7b` | 모델 받기 | `docker pull` |
| `ollama list` | 받은 모델 목록 | `docker images` |
| `ollama ps` | **지금 메모리에 올라간** 모델 | `docker ps` |
| `ollama run qwen2.5:7b` | 터미널에서 대화 (`/bye` 로 종료) | 테스트용 콘솔 |
| `ollama show qwen2.5:7b` | 모델 정보 (크기, 양자화, 컨텍스트 길이, 라이선스) | `docker inspect` |
| `ollama stop qwen2.5:7b` | 메모리에서 내리기 (파일은 남음) | |
| `ollama rm qwen2.5:7b` | 모델 파일 삭제 | `docker rmi` |

`ollama show qwen2.5:7b` 를 실제로 보면:

```
architecture    qwen2
parameters      7.6B        ← 파라미터 76억 개
context length  32768       ← 모델이 지원하는 최대 입력 길이 (토큰)
quantization    Q4_K_M      ← 4bit 양자화 (원래 약 15GB → 약 4.7GB)
License         Apache 2.0  ← 상용 사용 가능한지 꼭 확인
```

## 모델 이름 읽는 법

```
qwen2.5 : 7b
  │       └ 태그: 크기(7b = 70억 파라미터). 다른 예: 7b-instruct-q8_0
  └ 모델 계열 (Qwen 2.5, Alibaba)
```

| 용어 | 뜻 |
| --- | --- |
| `7b`, `14b`, `70b` | 파라미터 수 (B = billion). 클수록 똑똑하지만 무겁고 느리다 |
| `instruct` | 대화·지시 수행용으로 추가 학습된 버전. **우리가 쓰는 건 이것** |
| `q4_K_M`, `q8_0`, `fp16` | 양자화(숫자 정밀도). 낮을수록 작고 빠르지만 품질이 조금 떨어진다 |

메모리 감각: **파라미터 × 바이트**. 7B × 4bit(0.5바이트) ≈ 4GB + 여유분. → M2 24GB 맥은 7~8B 가 무난, 14B 는 가능, 70B 는 불가.
(자세한 계산: 번외 [`90-extra/04-llm-internals/01_memory_calc.py`](../90-extra/04-llm-internals/01_memory_calc.py))

## API — 두 종류가 있다

| | Ollama 자체 API | OpenAI 호환 API |
| --- | --- | --- |
| 경로 | `/api/chat`, `/api/generate`, `/api/embed` | `/v1/chat/completions`, `/v1/embeddings` |
| 모델 목록 | `/api/tags` | `/v1/models` |
| 쓰는 곳 | Ollama 전용 기능 (keep_alive, 세부 옵션) | **이 저장소의 앱 코드** (vLLM 과 같은 형식) |

```bash
# OpenAI 호환 (앱 코드와 같은 형식)
curl -s localhost:11434/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "qwen2.5:7b",
  "messages": [
    {"role": "system", "content": "고객지원 상담원 초안을 쓴다. 짧게."},
    {"role": "user", "content": "<ticket>환불 언제 되나요?</ticket>"}
  ]
}' | python3 -m json.tool

# 운영 점검용 (Ollama 자체 API)
curl -s localhost:11434/api/tags   # 받은 모델
curl -s localhost:11434/api/ps     # 메모리에 올라간 모델
```

> **API 키**: Ollama 는 인증이 없다. 그래서 코드에 `api_key="ollama"` 같은 아무 값이나 넣는다.
> → 운영에서 이 포트를 외부에 열면 **누구나 GPU 를 쓸 수 있다**. 앞단에 게이트웨이/방화벽을 둔다. (vLLM 은 `--api-key` 옵션이 있다)

## 동작 원리 — 왜 첫 요청만 느린가

```mermaid
sequenceDiagram
    participant A as 앱
    participant O as Ollama
    participant M as 메모리(GPU)
    A->>O: 요청 1
    O->>M: 모델 파일 로딩 (수 초~수십 초)
    M-->>O: 준비 완료
    O-->>A: 답변 (느림: 로딩 + 생성)
    A->>O: 요청 2 (5분 안에)
    O-->>A: 답변 (생성만)
    Note over O,M: 5분 동안 요청 없으면 메모리에서 내림 (keep_alive)
```

- step01b 실측: Python 첫 호출 **28.6초** (로딩 포함) → 이후 요청은 생성 시간만.
- **keep_alive** (기본 5분): 안 쓰면 모델을 내려서 메모리를 돌려준다. 운영에서는 첫 요청 지연이 문제라 길게 잡거나 서버 시작 시 미리 한 번 호출한다 (**워밍업**, JVM 워밍업과 같은 이유).
- 실제 `ollama ps` (요청 직후):
  ```
  NAME        SIZE    PROCESSOR  CONTEXT  RUNNER    UNTIL
  qwen2.5:7b  4.6 GB  100% GPU   4096     llamacpp  4 minutes from now
  ```
- `ollama ps` 의 `UNTIL` 열 = 언제 내려갈지, `PROCESSOR` 열 = GPU 로 도는지 (`100% GPU` 가 정상, CPU 가 섞이면 메모리 부족으로 느려진 것).

## 설정 (환경변수)

| 환경변수 | 기본값 | 의미 | 운영 관점 |
| --- | --- | --- | --- |
| `OLLAMA_HOST` | `127.0.0.1:11434` | 듣는 주소 | `0.0.0.0` 으로 열면 외부 접속 가능 → 보안 주의 |
| `OLLAMA_KEEP_ALIVE` | `5m` | 모델을 메모리에 유지하는 시간 | 첫 요청 지연 vs 메모리 |
| `OLLAMA_NUM_PARALLEL` | 자동 | 모델 하나가 동시에 처리하는 요청 수 | 동시 사용자 / 메모리 |
| `OLLAMA_MAX_LOADED_MODELS` | 자동 | 동시에 올릴 수 있는 모델 수 | LLM + 임베딩 모델 같이 쓸 때 |
| `OLLAMA_MAX_QUEUE` | 512 | 대기 요청 최대 수 (넘으면 거절) | 과부하 시 동작 |
| `OLLAMA_MODELS` | `~/.ollama/models` | 모델 저장 위치 | 디스크 용량, 반입 경로 |

설정을 바꿔서 띄울 때는 직접 실행이 가장 확실하다:

```bash
brew services stop ollama
OLLAMA_KEEP_ALIVE=30m OLLAMA_NUM_PARALLEL=2 ollama serve
```

> **컨텍스트 길이 주의**: 모델은 32K(32768) 를 지원하는데, 이 PC 에서 Ollama 가 실제로 잡은 컨텍스트는 **4096** 이다 (`ollama ps` 의 `CONTEXT` 열). RAG 로 문서를 많이 넣으면 **앞부분이 조용히 잘린다** → 04 RAG 단계에서 확인한다.

## 파일은 어디에 있나

```
~/.ollama/models/
├── manifests/   모델 이름표 (어떤 blob 들로 구성되는지)  ← Docker 이미지 manifest
└── blobs/       실제 모델 파일 (sha256 이름)             ← Docker 레이어
```

- 로그: `$(brew --prefix)/var/log/ollama.log` (brew services 로 띄운 경우). `ollama serve` 로 띄우면 터미널에 바로 나온다.
- 용량: `du -sh ~/.ollama/models` (지금 qwen2.5:7b 하나로 약 4.4GB)

## Modelfile — 나만의 모델 설정 만들기

`Dockerfile` 처럼 기존 모델 위에 설정을 얹는다. (모델을 새로 학습하는 게 아니다)

```dockerfile
# Modelfile
FROM qwen2.5:7b
PARAMETER temperature 0.3        # 낮을수록 답이 일정 (상담 초안은 낮게)
PARAMETER num_ctx 8192           # 컨텍스트 길이
SYSTEM "너는 고객지원 상담원의 답변 초안을 작성한다. 고객에게 비밀번호를 묻지 않는다."
```

```bash
ollama create support-draft -f Modelfile
ollama run support-draft
```

> 다만 이 저장소에서는 system 프롬프트를 **앱 코드에서** 관리한다 (버전 관리, 리뷰가 쉬움). Modelfile 은 "이런 것도 된다" 정도로.

## 폐쇄망에서는? (공공기관 환경)

인터넷이 없으면 `ollama pull` 이 안 된다. 방법은 두 가지:

1. **인터넷 되는 PC 에서 받아서 통째로 복사**: `~/.ollama/models` 폴더를 반입 → 대상 서버의 같은 위치(또는 `OLLAMA_MODELS`)에 둔다.
2. **GGUF 파일을 반입해서 등록**:
   ```dockerfile
   # Modelfile
   FROM ./qwen2.5-7b-instruct-q4_k_m.gguf
   ```
   ```bash
   ollama create qwen2.5:7b -f Modelfile
   ```

반입할 때 같이 챙길 것: 모델 **라이선스**, 파일 **해시값**(위·변조 확인), 버전 기록. (vLLM 은 GGUF 대신 Hugging Face 형식(safetensors) 폴더를 반입한다)

## 장애 대응 — 증상별 첫 확인

| 증상 | 확인 | 조치 |
| --- | --- | --- |
| 앱이 **503** / `Connection refused` | `curl localhost:11434/api/version` | `brew services start ollama` |
| **502**, `model "..." not found` | `ollama list` | 모델 이름 오타 수정 또는 `ollama pull` |
| 첫 요청만 매우 느림 | `ollama ps` 가 비어 있었나 | 정상 (모델 로딩). 워밍업 / keep_alive 조정 |
| 모든 요청이 느림 | `ollama ps` 의 `PROCESSOR` | CPU 가 섞이면 메모리 부족 → 더 작은 모델 / 다른 앱 종료 |
| 동시 요청 시 뒤 요청이 오래 기다림 | 로그, `OLLAMA_NUM_PARALLEL` | 개발 PC 한계. 운영은 vLLM |
| 맥이 버벅임 | 활동 모니터 메모리 압박 | `ollama stop <모델>` |
| 답이 중간에 끊김 (422) | 응답 `finish_reason=length` | `max-tokens` 늘리기 |
| `unknown model architecture: '...'` (예: `qwen25vl`) | 모델은 받았는데 **서빙 엔진이 그 모델 구조를 아직 지원 안 함** (2026-12-02: 0.40.19 의 llama-server 가 qwen2.5vl 미지원) | 지원하는 다른 모델 쓰기 (예: gemma3:4b). 버전 업은 stable 이 나오면, rc 는 운영 금지 |

step01b 에서 실제로 Ollama 를 내려 보니 앱은 **0.05초 만에 503** 을 돌려줬다 (연결 타임아웃을 짧게 잡은 효과).

## 버전 업그레이드 판단 (운영)

- 확인: `brew outdated ollama`, 공식 릴리스 목록 (stable / rc 구분)
- **rc(테스트판)는 운영·학습 메인 환경에 안 깐다.** 필요하면 다른 PC·컨테이너에서 따로 시험.
- 올린 뒤에는 쓰던 모델로 **회귀 확인**: 01 `05_local_llm.py`, 02 `03_mcp_local_llm.py`, 03 `03_pgvector.py` (응답·툴 호출·임베딩 차원)
- 사례 (2026-12-02): qwen2.5vl 이 안 열려서 업그레이드를 검토 → 0.40.19 가 이미 최신 stable, 원인은 엔진 미지원 → **업그레이드 안 함**, gemma3:4b 로 대체.

## Docker 로 띄우면? (참고)

```bash
docker run -d -p 11434:11434 -v ollama:/root/.ollama --name ollama ollama/ollama
```

- Linux + NVIDIA GPU 서버에서는 `--gpus all` 을 붙여 컨테이너로 운영할 수 있다.
- **Mac 에서는 Docker 안에서 Apple GPU 를 못 쓴다** → CPU 로만 돌아 매우 느리다. 그래서 이 저장소는 Mac 에서 Ollama 를 **brew 로 직접** 설치한다.

## 체크리스트

- [ ] Ollama 서버와 모델의 관계를 Tomcat/WAR 비유로 설명할 수 있다
- [ ] `ollama list` 와 `ollama ps` 의 차이를 안다
- [ ] 첫 요청이 느린 이유와 keep_alive 를 설명할 수 있다
- [ ] `qwen2.5:7b`, `Q4_K_M` 이 무슨 뜻인지 안다
- [ ] Ollama 를 내렸을 때 / 모델 이름이 틀렸을 때 앱 응답(503/502)을 확인했다
- [ ] 폐쇄망에 모델을 반입하는 방법 두 가지를 말할 수 있다
