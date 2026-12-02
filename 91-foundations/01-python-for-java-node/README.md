# 01. Java / Node 개발자를 위한 Python

> 문법 교재가 아니다. Java(Spring)나 Node(JS/TS)에 익숙한 사람이 이 저장소의 Python 예제를 **읽고 고칠 때 실제로 걸리는 것**만 모았다.
> 레벨: 🟢 입문 · 예상 시간: 2~3시간 · 선행: 없음 · 상태: ✅ 완료

## 왜 운영자가 알아야 하나

- 자체 LLM 서비스 주변 코드(FastAPI AI 서버, 평가 스크립트, 로그 분석, MCP 서버)는 거의 다 Python 이다. 장애가 나면 **남이 쓴 Python 을 읽어야** 한다.
- 운영 중 만나는 에러의 상당수가 Python 특유의 것이다: `ModuleNotFoundError`(환경 문제), 순환 import, `422`(pydantic 검증), "동시 요청이 늘면 다 같이 느려져요"(이벤트 루프 막힘).
- Java/Node 의 감각으로 짐작하면 틀리는 지점(import 가 실행이다, 타입힌트는 검사 안 한다, async 안의 동기 호출)이 정해져 있다. 그것만 알면 된다.

## 개념

### 1. 한눈에 비교: Java | Node(JS) | Python

| 주제 | Java (Spring) | Node (JS/TS) | Python | 걸리는 지점 |
| --- | --- | --- | --- | --- |
| 타입 · 컴파일 | 정적 타입, `javac` 가 먼저 검사 | 동적 타입. TS 는 힌트 + `tsc` 검사 | 동적 타입. **타입힌트는 TS 처럼 힌트일 뿐**, 검사는 `mypy`(≈ `tsc --noEmit`) | 틀린 타입도 **호출해야** 터진다. JS 처럼 자동 형변환(`"5"+1`)은 안 하고 TypeError |
| import | 이름만 가져오는 컴파일 지시문 | `require`/ESM: 파일 **실행** + `require.cache` | 파일 **실행** + `sys.modules` 캐시 (Node 와 거의 같다) | import 시점에 무거운 일(모델 로딩, DB 연결)을 하면 import 만으로 느려지고 실패 |
| 모듈 변수 | `@Bean` 싱글톤 | 모듈 스코프 변수 = 싱글톤 | 모듈 변수 = 싱글톤 (`common.py` 의 클라이언트) | 테스트에서 상태가 남는다 |
| 순환 의존 | 클래스끼리 서로 참조 OK | 순환 require → 빈 객체 `{}` 받고 나중에 터짐 | `ImportError: ... partially initialized module` 로 **바로** 터짐 | 공통 부분을 세 번째 모듈로 |
| 블록 | `{ }` | `{ }` | **들여쓰기(공백 4칸)** 가 문법 | 탭/공백 섞으면 `IndentationError` |
| 이름 규칙 | `camelCase` | `camelCase` | `snake_case` (클래스만 `CamelCase`) | JSON 경계에서 변환 (pydantic `alias` ≈ `@JsonProperty`) |
| 값 없음 | `null` | `null` / `undefined` | `None`, 비교는 `is None` | `0`, `""`, `[]` 도 if 에서 거짓 |
| 리스트 | `ArrayList` | `Array` | `list` `[1, 2]` | |
| 맵 | `HashMap` | 객체 `{}` / `Map` | `dict` (넣은 순서 유지) | 없는 키 `d["x"]` 는 null/undefined 가 아니라 **KeyError** → `.get("x", 기본값)` |
| 컬렉션 변환 | `stream().filter().map()` | `.filter().map()` | comprehension `[f(x) for x in xs if p(x)]` | |
| 자원 정리 | try-with-resources | `try/finally`, `using`(신규) | `with open(...) as f:` | |
| 예외 | checked + unchecked | `throw`/`catch`, Promise reject | `try/except/else/finally`, 전부 unchecked | 무슨 예외가 나는지 시그니처에 안 보인다 |
| 어노테이션 | `@Transactional` = 표시 + Spring AOP 프록시 | TS 데코레이터 (NestJS `@Get()`) | 데코레이터 = **함수를 감싸는 함수** (손으로 짠 AOP) | `@app.get` 도 import 때 실행되어 등록된다 |
| DTO | `record`, Lombok, Bean Validation | TS interface + zod | `@dataclass`(검사 X), **pydantic**(검사 O) | FastAPI 의 422 = pydantic 검증 실패 |
| 동시성 | 스레드 per 요청 (MVC), WebFlux 이벤트 루프 | **이벤트 루프** 하나 | `asyncio` 이벤트 루프 (≈ Node) + GIL | 과학·AI 라이브러리가 전부 **동기**라 Node 보다 훨씬 잘 막힌다 |
| 의존성 | Gradle/Maven, 프로젝트별 | `package.json` + 프로젝트 로컬 `node_modules` | **conda env**(이 저장소) / venv. 전역 Python 에 설치하지 않는다 | env 를 안 켜면 `ModuleNotFoundError` |

### 2. import 는 실행이다

```mermaid
flowchart LR
    A["main.py<br/>import common"] -->|처음| B["common.py 위에서부터 실행<br/>client = OpenAI(...)"]
    B --> C["sys.modules['common'] 에 저장<br/>(≈ Node require.cache, Spring 싱글톤 빈)"]
    D["rag.py<br/>import common"] -->|두 번째부터| C
    C --> E["같은 client 객체 공유"]
```

순환 import 가 터지는 이유도 이 그림으로 설명된다: a.py 가 실행 **도중**에 b.py 를 실행하고, b.py 가 a.py 의 이름을 찾는데 a.py 는 아직 그 줄까지 안 왔다.

### 3. async 와 이벤트 루프: 동기 계산이 루프를 막는다

```mermaid
sequenceDiagram
    participant L as 이벤트 루프 (스레드 1개)
    participant A as 요청 A
    participant B as 요청 B (헬스체크)
    A->>L: async def 안에서 동기 LLM 호출 (0.5초)
    Note over L: 0.5초 동안 아무 일도 못 함
    B--xL: 대기... (타임아웃 위험)
    A->>L: await asyncio.to_thread(동기호출)
    Note over L: 스레드에 넘기고 바로 다음 일
    B->>L: 즉시 처리
```

| 해결 | 언제 |
| --- | --- |
| async 클라이언트 (`AsyncOpenAI`, `httpx.AsyncClient`) | LLM/HTTP 호출. 가장 좋다 |
| `await asyncio.to_thread(f, ...)` | 동기 라이브러리밖에 없을 때 (WebFlux `subscribeOn(boundedElastic)`, Node `worker_threads` 와 같은 역할) |
| FastAPI 엔드포인트를 그냥 `def` 로 | FastAPI 가 알아서 스레드 풀에서 실행 |
| 별도 프로세스 / 추론 서버 (vLLM) | 무거운 모델 추론 (GIL 때문에 스레드로는 계산이 안 빨라진다) |

### 4. 가상환경: conda env = 프로젝트별 의존성

Gradle 프로젝트마다 의존성이 따로인 것, Node 프로젝트마다 `node_modules` 가 따로인 것처럼, Python 은 **환경(env)** 을 따로 만든다. 이 저장소는 conda 의 `ai-basic` 환경을 쓰고 의존성 목록은 `environment.yml`(≈ `package.json`, `build.gradle`) 에 있다.

```bash
conda activate ai-basic                         # ≈ 이 프로젝트의 node_modules 를 쓰겠다
conda env update -f environment.yml --prune     # ≈ npm ci / gradle build --refresh-dependencies
python -c "import sys; print(sys.executable)"   # 지금 어느 Python 인지 (문제의 절반은 이걸로 풀린다)
```

### 5. 자주 보는 에러표

| 에러 | 뜻 | Java/Node 로 치면 | 먼저 볼 것 |
| --- | --- | --- | --- |
| `ModuleNotFoundError: No module named 'pandas'` | 지금 Python 에 그 패키지가 없다 | `ClassNotFoundException` / `Cannot find module` | `conda activate ai-basic` 했나, `sys.executable` 이 env 안인가 |
| `ImportError: cannot import name 'X' from partially initialized module` | 순환 import | Node 순환 require 의 `undefined` | 두 모듈이 서로 import 하는지. 공통 부분 분리 |
| `IndentationError` / `TabError` | 들여쓰기 칸 수 불일치, 탭·공백 섞임 | 중괄호 짝 안 맞음 | 에디터 "공백 4칸" 설정 |
| `KeyError: 'x'` | dict 에 없는 키 | `map.get` 이 null 대신 예외 | `.get("x")`, 데이터 스키마 |
| `TypeError: ... NoneType ...` | None 에 연산/호출 | `NullPointerException` | 앞 함수가 값을 return 했나 |
| HTTP `422 Unprocessable Entity` | FastAPI 요청이 pydantic 검증 실패 | `@Valid` 실패 → 400 | 응답 body 의 `detail[].loc` (어느 필드) |
| `RuntimeError: asyncio.run() cannot be called from a running event loop` | 이미 루프가 도는 곳(Jupyter, FastAPI)에서 `asyncio.run` | | `await` 를 쓰거나 별도 스레드에서 실행 (03 파일 `run()`) |

## 예제 파일

모든 파일은 노트북(.ipynb)이다. `jupyter lab 91-foundations` 로 열고 위에서부터 실행한다.

| 파일 | 배우는 것 |
| --- | --- |
| [01_syntax_vs_java_node.ipynb](01_syntax_vs_java_node.ipynb) | 타입, import = 실행 / 싱글톤, 순환 import 재현, 들여쓰기·None, list/dict/comprehension, with, 예외, 데코레이터, snake_case |
| [02_typing_pydantic.ipynb](02_typing_pydantic.ipynb) | 타입힌트는 검사 안 함, dataclass = record, pydantic 고객 문의 DTO 검증(422 의 정체), LLM JSON 출력 검증 |
| [03_async_pitfall.ipynb](03_async_pitfall.ipynb) | async 안의 동기 호출이 루프를 막는 것을 시간 측정, `to_thread` / async 클라이언트로 해결, CPU 계산과 GIL |

## 실행 & 확인

아래는 실제로 돌린 출력 일부다.

`01_syntax_vs_java_node` — import 는 한 번만 실행되고, 순환 import 는 바로 터진다:

```
첫 번째 import:
  [llm_config.py 실행됨] 클라이언트 만드는 중...
두 번째 import (출력이 없어야 한다 = 다시 실행 안 함):
다른 곳에서 가져온 모듈의 call_count: 1 | 같은 객체인가: True
ImportError: cannot import name 'helper_a' from partially initialized module 'svc_a' (most likely due to a circular import)
```

`02_typing_pydantic` — 같은 잘못된 입력을 dataclass 는 그냥 받고, pydantic 은 4개 필드를 한 번에 거부한다:

```
이상: TicketRecord(ticket_id='일', category='아무거나', text='', priority='높음', tags=[])
ValidationError: 에러 4개
  - ('ticketId',): int_parsing / Input should be a valid integer, unable to parse string as an integer
  - ('category',): literal_error / Input should be '배송', '환불', '교환', '계정' or '기타'
  - ('text',): string_too_short / String should have at least 1 character
  - ('priority',): less_than_equal / Input should be less than or equal to 5
거부 → {"category": "환불요청", "confidence": 0.8} | Input should be '배송', '환불', '교환', '계정' or '기타'
```

`03_async_pitfall` — 0.5초 LLM 호출 3건 동시 (시간은 PC 부하에 따라 달라진다. 아래는 부하가 높은 상태의 측정이라 **대략값**으로 볼 것):

```
나쁜 예: async 안에서 동기 호출        요청 3개 총 1.54초 | 루프 최대 멈춤 1.56초
해결 1: asyncio.to_thread             요청 3개 총 0.57초 | 루프 최대 멈춤 0.11초
해결 2: async 클라이언트               요청 3개 총 0.53초 | 루프 최대 멈춤 0.12초
CPU 계산: async 안에서 직접            요청 3개 총 11.16초 | 루프 최대 멈춤 11.16초
CPU 계산: to_thread                   요청 3개 총 4.55초 | 루프 최대 멈춤 0.54초
```

- 볼 것: 동기 호출은 3건이 **줄 서서** 약 1.5초(= 0.5 × 3), 루프도 그만큼 멈춘다. 해결하면 약 0.5초(가장 긴 요청 하나만큼).
- CPU 계산은 to_thread 로 넘겨도 GIL 때문에 계산 자체는 빨라지지 않는 게 원칙이다. 대신 **루프 멈춤이 크게 준다**(헬스체크가 산다). 부하가 낮은 PC 에서는 CPU 두 줄의 총 시간이 비슷하게 나온다.

## 실습 과제 (`practice/`)

| 파일 | 할 일 | 정답 |
| --- | --- | --- |
| [practice/ex01_convert_java.ipynb](practice/ex01_convert_java.ipynb) | Java 풍 인덱스 for 루프(느린 요청 필터, 5xx 엔드포인트별 집계, 모델 목록)를 comprehension / `dict.get` / set 으로 바꾸기 (TODO 3곳) | [practice/solutions/ex01_convert_java.ipynb](practice/solutions/ex01_convert_java.ipynb) (채점 기준: 같은 파일의 `java_style_report()`, 문법: `01_syntax_vs_java_node.ipynb` 5번) |

TODO 가 비어 있으면 "TODO 를 채우세요" 가 나온다. 다 채우면 (요청 로그 7,279건 기준):

```
성공! Java 풍 코드와 결과가 같다.
  5초 이상 느린 요청 2851건, 5xx 엔드포인트별 {'/rag': 7, '/chat': 11, '/classify': 6}, 모델 ['qwen2.5:7b']
```

더 해 보기:
1. `02_typing_pydantic` 의 `TicketIn` 에 `email: str` 필드를 추가하고 형식 검사(`pattern=`)를 걸어 보기.
2. `03_async_pitfall` 의 `N_REQUESTS` 를 10 으로 늘리면 나쁜 예의 총 시간은? (예상: 약 5초)

## 실무 연결

| 어디 | 이어지는 내용 |
| --- | --- |
| 메인 코스 [01-llm-api](../../01-llm-api/README.md) | `common.py` 의 모듈 변수 클라이언트 (= import 실행, 싱글톤) |
| 메인 코스 [02-tool-calling-mcp](../../02-tool-calling-mcp/README.md) | 툴 인자 JSON 검증 → pydantic, 데코레이터로 툴 등록 |
| 메인 코스 [07-llmops](../../07-llmops/README.md) | FastAPI AI 서버의 지연·동시성, "사용자가 늘면 다 같이 느려진다" 원인 |
| 90-extra 01-data | for 루프 → numpy/pandas 벡터 연산 (이 장의 comprehension 다음 단계) |
| 90-extra 06-multimodal, 07-capstone | LLM/VLM 응답 JSON 을 검증하는 코드 (pydantic 감각) |
| [docs/integration-java-node.md](../../docs/integration-java-node.md) | 기존 Spring / Node 백엔드에서 Python AI 서버·LLM 을 붙이는 방법 3가지 |
| [92-python-in-browser](../../92-python-in-browser/) | 브라우저(WebAssembly)에서 Python 을 돌리는 Pyodide (번외 참조) |

운영 중 이런 질문에 답할 수 있게 된다:
- "배포했더니 `ModuleNotFoundError` 가 나요" → 서버의 Python 이 어느 env 인지(`sys.executable`), 의존성 목록에 빠졌는지.
- "Spring 에서 AI 서버 부르면 422 가 와요" → 응답 body 의 `loc` 필드, camelCase/snake_case alias.
- "동시 사용자 10명만 넘으면 응답이 다 같이 느려져요" → `async def` 안 동기 LLM 호출 / 모델 추론. `to_thread`, async 클라이언트, 추론 서버 분리.

## 체크리스트

- [ ] import 가 "파일 실행 + 캐시" 라는 것과, 모듈 변수가 싱글톤처럼 동작하는 이유를 설명할 수 있다
- [ ] 순환 import 에러 메시지를 보고 원인을 안다
- [ ] `None`, `0`, `""` 가 if 에서 모두 거짓이라는 것과 `is None` 을 쓸 때를 안다
- [ ] list/dict comprehension 으로 Java stream / JS `filter().map()` 코드를 옮길 수 있다
- [ ] 타입힌트는 검사하지 않고, pydantic 은 검사한다는 차이와 FastAPI 422 의 관계를 안다
- [ ] 데코레이터를 "함수를 감싸는 함수" 로 설명할 수 있다
- [ ] `async def` 안의 동기 호출이 왜 모든 요청을 느리게 하는지, 고치는 방법 2가지를 안다
- [ ] conda env 가 무엇이고 `ModuleNotFoundError` 가 나면 무엇부터 보는지 안다

## 다음

→ [02. AI 에 필요한 수학](../02-math/): 벡터·행렬곱, 미분, 확률(p95, 베이즈 알람), softmax 와 temperature 를 코드로 확인한다.
