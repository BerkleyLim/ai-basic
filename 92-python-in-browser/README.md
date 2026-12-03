# 92. 번외: 브라우저에서 Python 실행 (Pyodide / WebAssembly)

> 서버 없이 **브라우저 안에서** Python + numpy 를 돌린다. 가벼운 전처리·간단 추론·교육 데모용. LLM 은 여전히 서버(vLLM)다.
> 레벨: 🔵 참조 (알아만 두면 되는 것) · 예상 시간: 1시간 · 선행: [91-foundations/01 Python](../91-foundations/01-python-for-java-node/), [91-foundations/02 수학](../91-foundations/02-math/) 코사인 · 상태: ✅ 완료 (Chrome 실측 포함)

## 왜 운영자가 알아야 하나

- 프론트 개발자가 "Python 코드 그대로 브라우저에서 돌려도 돼요?" 라고 물을 때, **되는 것과 안 되는 것**을 바로 답해야 한다.
- 폐쇄망에서는 공개 CDN 을 못 쓴다. Pyodide 를 쓰는 화면이 있다면 **배포 파일을 사내 정적 서버에 올리는 것**이 운영 일이 된다.
- 개인정보가 담긴 문의 내용을 서버로 보내지 않고 브라우저에서 먼저 처리(마스킹, 분류 힌트)하는 선택지가 생긴다.
- 반대로 "브라우저에서 LLM 돌리면 GPU 서버 안 사도 되죠?" 에는 **아니라고** 근거를 대야 한다.

## 개념

### 1. 용어

| 용어 | 한 줄 | Java / Node 비유 |
| --- | --- | --- |
| WebAssembly (WASM) | 브라우저가 거의 네이티브 속도로 실행하는 **바이트코드 형식** | 브라우저 안의 JVM 바이트코드 |
| Pyodide | CPython 인터프리터와 numpy 등을 WASM 으로 컴파일해 둔 배포판 | 브라우저에 JVM 을 내려받아 jar 를 돌리는 것 (옛 Applet 과 비슷한 발상, 대신 샌드박스 안) |
| `indexURL` | Pyodide 본체·패키지 파일을 받아 올 주소 | Maven 저장소 URL / npm registry |
| `loadPackage("numpy")` | 필요한 패키지(WASM 빌드된 wheel)를 받아 로드 | 런타임에 jar 를 동적으로 로딩 |
| `pyodide.globals.get("f")` | Python 함수를 JS 에서 부르기 | JNI / Node 의 네이티브 애드온 호출 |

### 2. 역할 분담: 서버 Python / 브라우저 Python / 서버 LLM

```mermaid
flowchart LR
    subgraph Browser["브라우저 (사용자 PC)"]
        UI["화면 (JS/TS)"] --> PY["Pyodide<br/>numpy 전처리 · 작은 모델 추론<br/>개인정보 마스킹"]
    end
    subgraph Server["사내 서버"]
        API["Spring / Node 백엔드<br/>인증 · 권한 · 트랜잭션"] --> AI["Python AI 서버 (FastAPI)<br/>RAG · 평가 · 문서 파싱"]
        AI --> LLM["vLLM (GPU)<br/>LLM 추론"]
        STATIC["정적 서버 / Nginx<br/>Pyodide 배포 파일"]
    end
    PY -->|"가공된 결과만"| API
    STATIC -. "indexURL (폐쇄망)" .-> PY
```

| 자리 | 무엇을 | 무엇은 안 됨 |
| --- | --- | --- |
| 브라우저 Python (Pyodide) | 입력 검증·전처리, 키워드 벡터·코사인, 작은 로지스틱 회귀 추론, 차트용 집계, 교육 데모 | LLM, 임베딩 모델(수백 MB), DB 접근, 비밀값 사용 (브라우저 코드는 전부 사용자에게 보인다) |
| 서버 Python (FastAPI) | RAG, 문서 파싱, 평가, LLM 호출 오케스트레이션 | |
| 서버 LLM (vLLM) | 7B 이상 모델 추론 (GPU 14GB+) | |

### 3. Pyodide 가 지원하는 것 / 제약

| 항목 | 상태 |
| --- | --- |
| 순수 Python 표준 라이브러리 | ✅ 대부분 |
| numpy, pandas, scikit-learn, scipy, matplotlib | ✅ Pyodide 가 WASM 으로 빌드해 둔 패키지 |
| PyTorch, TensorFlow, vLLM, CUDA | ❌ (GPU·대형 네이티브 라이브러리) |
| 소켓, `requests` | ❌ 소켓 없음. JS `fetch` 를 거치는 `pyodide.http` 만, CORS 제약 |
| 스레드, multiprocessing | ❌ 사실상 단일 스레드. 무거운 계산은 Web Worker 로 분리해야 화면이 안 멈춘다 |
| 첫 로딩 | 본체만 약 14MB(압축 전: wasm 10.1MB + stdlib 2.4MB + js 1.3MB), numpy 3.1MB 추가. 패키지를 더하면 수십 MB. 두 번째부터 브라우저 캐시 |
| 속도 | 네이티브 CPython 보다 느리다 (대략 수 배). numpy 연산은 WASM 이라 그나마 빠름 |

### 4. Java / Node 개발자는 언제 이걸 고르나

| 상황 | 선택 |
| --- | --- |
| 데이터 팀이 만든 Python 전처리 코드를 프론트에서 그대로 재사용하고 싶다 | ✅ Pyodide (JS 로 다시 짜면 결과가 미묘하게 달라진다) |
| 문의 원문을 서버로 보내기 전에 브라우저에서 주민번호·전화번호를 가려야 한다 | ✅ (정규식이면 JS 로도 충분. Python 코드 재사용이 목적일 때) |
| 교육·데모 페이지에서 설치 없이 numpy 실습 | ✅ (JupyterLite 가 이 방식) |
| 간단한 계산이라 JS 로 10줄이면 된다 | ❌ JS 로. 수십 MB 로딩은 과하다 |
| LLM 답변 생성 | ❌ 서버 vLLM. Node 백엔드에서 OpenAI 호환 API 로 호출 → [docs/integration-java-node.md](../docs/integration-java-node.md) |
| 모바일 저사양 기기 사용자가 많다 | ❌ 로딩·메모리 부담 |

### 5. 운영 포인트: 폐쇄망 배포

인터넷이 안 되는 환경에서는 `cdn.jsdelivr.net` 을 못 쓴다. JDBC 드라이버 jar 를 사내 Nexus 에 올리듯:

1. 인터넷 되는 곳에서 Pyodide 릴리스(full 번들, 예: `pyodide-0.27.7.tar.bz2`)를 받아 반입 절차를 거친다.
2. 사내 정적 서버(Nginx 등)의 `/pyodide/v0.27.7/full/` 에 풀어 둔다. `.wasm` 은 `Content-Type: application/wasm` 으로 서빙(대부분 기본값), gzip/brotli 압축 켜기.
3. html 의 `PYODIDE_INDEX_URL` 상수만 사내 주소로 바꾼다. `loadPackage` 도 같은 주소에서 받는다.
4. 버전을 경로에 넣어 두고 캐시를 길게(immutable). 업그레이드는 새 경로로 → 롤백이 쉽다.
5. 모니터링: 정적 서버 접근 로그에서 `pyodide.asm.wasm` 404/느린 응답 = 화면 "로딩 중" 에서 멈춤 민원의 원인.

## 예제 파일

| 파일 | 배우는 것 | 실행 |
| --- | --- | --- |
| [support_calc.py](support_calc.py) | 브라우저와 로컬이 **같이 쓰는** 계산 코드: 키워드 벡터 → FAQ 코사인 유사도, 작은 로지스틱 회귀로 "긴급" 확률 | (아래 두 파일이 불러 씀) |
| [pyodide_demo.html](pyodide_demo.html) | Pyodide 로드 → numpy 로드 → `support_calc.py` 를 fetch 해 브라우저에서 실행 → 결과 표·JSON 표시 | `python -m http.server -d 92-python-in-browser 8000` → http://localhost:8000/pyodide_demo.html |
| [01_same_calc_local.ipynb](01_same_calc_local.ipynb) | 같은 계산을 로컬 CPython + numpy 로 실행해 결과가 같음을 확인, 브라우저에 못 올리는 것 체크 | `jupyter lab 92-python-in-browser` |

`file://` 로 html 을 직접 열면 `fetch("support_calc.py")` 가 막힌다. 꼭 `http.server` 로 띄운다.

## 실행 & 확인

`01_same_calc_local` (로컬 CPython 3.12, numpy 2.5.5) 실제 출력:

```
- 택배가 아직도 도착 안 했어요!! 배송 조회가 안 돼요
    1위 FAQ: 배송 조회·지연 (0.6299) | 긴급 확률 52.5%
- 불량이라 환불이나 교환 급하게 해주세요!
    1위 FAQ: 교환·불량 (0.6325) | 긴급 확률 83.2%
- 비밀번호를 바꿨는데 로그인이 안 됩니다
    1위 FAQ: 계정·로그인 문제 (0.8660) | 긴급 확률 19.8%
```

같은 `support_calc.py` 를 **Pyodide 0.27.7 (numpy 2.0.2, WASM)** 에서 돌린 결과 — 브라우저 대신 Node.js 20 에서 npm `pyodide@0.27.7` 로 실행해 확인했다:

```
{"text":"택배가 아직도 도착 안 했어요!! 배송 조회가 안 돼요", ..., "ranking":[["배송 조회·지연",0.6299],...],"urgent_prob":0.525,"numpy":"2.0.2"}
{"text":"불량이라 환불이나 교환 급하게 해주세요!", ..., "ranking":[["교환·불량",0.6325],["환불·취소 절차",0.4243],...],"urgent_prob":0.832,"numpy":"2.0.2"}
{"text":"비밀번호를 바꿨는데 로그인이 안 됩니다", ..., "ranking":[["계정·로그인 문제",0.866],...],"urgent_prob":0.1978,"numpy":"2.0.2"}
```

→ numpy 버전이 달라도(2.5.5 vs 2.0.2) 순위·점수·확률이 모두 같다. 숫자 표기만 다르다 (Python `0.0` / JS `0`).

- **브라우저 확인 (Chrome, 2026-12-03)**: 화면에 `준비 완료: Pyodide 0.27.7, Python 3.12.7, numpy 2.0.2 · 로딩 5.8초`, "샘플 3건 한 번에" 결과가 위 Node 결과와 숫자까지 같다 (0.6299 / 52.5%, 0.6325·0.4243 / 83.2%, 0.866 / 19.8%). 콘솔 오류 없음.
- 로딩 시간은 네트워크와 PC 에 따라 크게 다르다 (첫 방문 수 초~수십 초, 캐시 후 수 초).

## 실습 과제

1. `support_calc.py` 의 `VOCAB` 에 "주문번호" 를 추가하고, `URGENT_W` 에도 가중치 하나를 추가한 뒤 노트북과 html 결과가 계속 같은지 확인.
2. html 의 `PYODIDE_INDEX_URL` 을 로컬 주소로 바꿔 보기: npm 이나 릴리스 파일로 Pyodide 를 받아 `92-python-in-browser/pyodide/` 에 두고 `http://localhost:8000/pyodide/` 로 (폐쇄망 배포 연습). 받은 파일은 커밋하지 않는다.
3. 문의 원문에서 전화번호(`010-\d{4}-\d{4}`)를 `***` 로 가리는 함수를 `support_calc.py` 에 추가하고, 화면에 "서버로 보낼 텍스트" 로 표시해 보기.

## 실무 연결

| 어디 | 이어지는 내용 |
| --- | --- |
| [91-foundations/01 Python](../91-foundations/01-python-for-java-node/) | 같은 Python 코드가 서버·브라우저에서 도는 조건 (동기, 단일 스레드, 네트워크 없음) |
| [91-foundations/02 수학](../91-foundations/02-math/) | 코사인 유사도, 로지스틱(sigmoid) |
| 메인 코스 [03-embedding-vectordb](../03-embedding-vectordb/README.md) | 진짜 임베딩 검색은 서버 pgvector. 여기 키워드 벡터는 그 축소판 |
| 메인 코스 [07-llmops](../07-llmops/README.md) | 정적 파일 서빙·캐시·폐쇄망 배포 |
| [docs/integration-java-node.md](../docs/integration-java-node.md) | Spring / Node 백엔드에서 LLM·Python AI 서버 연동 |

운영 중 이런 질문에 답할 수 있게 된다:
- "브라우저에서 모델 돌리면 서버 비용 안 들죠?" → 작은 모델(수 MB 가중치)만. LLM 은 vLLM 서버.
- "폐쇄망에서 데모 화면이 '로딩 중' 에서 멈춰요" → CDN 주소. `indexURL` 을 사내 정적 서버로, 정적 서버 로그에서 wasm 404 확인.
- "개인정보를 서버로 안 보내고 처리할 수 있나요?" → 전처리·마스킹은 브라우저에서 가능. 단 브라우저 코드는 사용자가 다 볼 수 있으니 비밀값·권한 판단은 서버에.

## 체크리스트

- [ ] WebAssembly 와 Pyodide 를 한 줄씩 설명할 수 있다
- [ ] Pyodide 에서 되는 패키지(numpy, pandas, sklearn)와 안 되는 것(torch, 소켓, 스레드)을 안다
- [ ] 브라우저 Python / 서버 Python / 서버 LLM 의 역할을 나눌 수 있다
- [ ] 폐쇄망에서 `indexURL` 을 사내 정적 서버로 바꾸는 절차를 안다
- [ ] 같은 계산 코드를 로컬과 브라우저에서 돌려 결과를 비교하는 방법을 안다
