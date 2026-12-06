"""Colab 노트북 9개(00~08)를 만들고, 노트북이 쓰는 파일을 colab/ 안에 복사한다.

    python colab/build_notebooks.py           # 파일 복사(동기화) + 노트북 생성
    python colab/build_notebooks.py --check   # colab/ 안 사본이 저장소와 같은지만 검사 (다르면 종료 코드 1)

쓰는 법: **colab 폴더를 통째로 Google Drive 에 올린다** (예: 내 드라이브/colab). 이 폴더가 프로젝트 루트다.
  - 노트북이 쓰는 파이썬·문서·평가셋은 colab/ 안에 저장소와 **같은 상대 경로**로 들어 있다 (colab/04-rag/common.py …).
    05·08 이 04·06·02 를 경로로 불러 쓰기 때문에 경로를 지킨다.
  - 노트북은 Drive 를 연결하고 이 폴더로 들어가서 파일을 실행한다. 결과(평가 보고서 등)도 이 폴더에 남는다.
  - 저장소 코드를 고치면 이 생성기를 다시 돌려 사본을 맞춘다 (사본을 손으로 고치지 않는다).
  - 09 (Spring·Node·Python 백엔드)는 노트북 대상이 아니다. 세 언어 프로젝트로 돌린다.
"""

import argparse
import ast
import filecmp
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent          # 저장소의 colab/ = Drive 에 올라갈 루트
ROOT = HERE.parent                    # 저장소 루트 (사본의 원본)
REPO = "BerkleyLim/ai-basic"
GH = f"https://github.com/{REPO}/blob/main/"
LLM = "qwen2.5:7b"
EMB = "bge-m3"
ROOT_FILE = "/content/.colab_root"    # Drive 연결 셀이 찾은 colab 폴더 경로를 적어 둔다 (세션 재시작 후에도 읽게)
OWN = ["setup.sh", "nb.py", "rerank_server.py"]   # colab/ 에만 있는 파일 (사본 아님)


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True)}


def link(path: str, label: str | None = None) -> str:
    return f"[{label or path}]({GH}{path})"


def header(name: str, title: str, learn: list[str], minutes: str, setup: str, gpu: bool = True) -> list[dict]:
    files = expand(FILES.get(name, []))
    need = OWN[:2] + files
    table = "\n".join(f"| `{f}` | {describe(f)} |" for f in files)
    cells = [
        md(f"""
# {title}

배우는 것:
{chr(10).join(f"- {x}" for x in learn)}

**쓰는 법**
1. `colab` 폴더를 **통째로** Google Drive 에 올린다 (예: `내 드라이브/colab`). 이 폴더가 프로젝트 루트다
2. Drive 에서 이 노트북을 더블클릭 → Colab 으로 열기
3. **런타임 → 런타임 유형 변경 → T4 GPU**
4. 위에서부터 차례로 실행 (준비 {minutes}). 결과(보고서 등)는 Drive 의 colab 폴더에 남는다

- DB(PostgreSQL + pgvector)·LLM(Ollama)은 Colab 런타임 **안에** 설치한다. 외부 DB·서버·Docker 필요 없음 (설치 때 인터넷만)
- 포트·계정·DB 이름은 내 PC 와 같다 (5433, ai/ai, ai_basic) → 코드 기본값을 안 바꾼다
- (참고) 설명 원문: {link(name + '/README.md', '단계 README')}
"""),
        code("""
# GPU 확인 — "GPU: Tesla T4, 15360 MiB" 처럼 나오면 된다
import shutil, subprocess
if shutil.which("nvidia-smi"):
    out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True).stdout.strip()
    print("GPU:", out or "(nvidia-smi 는 있지만 GPU 를 못 찾음 → 런타임 다시 연결)")
else:
    print("GPU 없음 → 메뉴 '런타임 → 런타임 유형 변경 → T4 GPU' 후 다시 실행 (CPU 면 LLM 이 매우 느리다)")
"""),
        md("## 준비 1. Google Drive 연결 → colab 폴더(루트)로 들어가기"),
        code(f"""
# 처음 한 번 Google 계정 허용 창이 뜬다 → 허용
import os, glob
from google.colab import drive
drive.mount("/content/drive")

COLAB_DIR = ""   # 자동으로 못 찾으면 직접 적는다. 예: "/content/drive/MyDrive/colab"
if not COLAB_DIR:
    candidates = ["/content/drive/MyDrive/colab"] + sorted(glob.glob("/content/drive/MyDrive/*/colab")) \\
               + sorted(os.path.dirname(p) for p in glob.glob("/content/drive/MyDrive/**/setup.sh", recursive=True))
    COLAB_DIR = next((c for c in candidates if os.path.isfile(os.path.join(c, "setup.sh"))
                      and os.path.isfile(os.path.join(c, "nb.py"))), "")
assert COLAB_DIR, "Drive 에서 colab 폴더(setup.sh, nb.py 가 있는 곳)를 못 찾음 → 위 COLAB_DIR 에 경로를 직접 적는다"
open("{ROOT_FILE}", "w").write(COLAB_DIR)
os.chdir(COLAB_DIR)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"   # Drive 에 __pycache__ 를 만들지 않게

need = {json.dumps(need, ensure_ascii=False)}
missing = [f for f in need if not os.path.exists(f)]
print("루트:", COLAB_DIR)
print(f"이 노트북이 쓰는 파일 {{len(need) - len(missing)}}/{{len(need)}}개 있음")
assert not missing, f"없는 파일: {{missing}} → colab 폴더를 통째로 다시 올린다"
"""),
        md(f"""
## 준비 2. 파이썬 패키지 — 이 노트북 코드가 실제로 import 하는 것만

Colab 에 이미 깔린 패키지는 버전을 건드리지 않는다 (건드리면 Colab 기본 패키지와 충돌 경고가 나고 세션 재시작을 요구한다).
"""),
        code(packages_cell(name)),
        md("## 준비 3. Ollama·PostgreSQL 설치 ([`setup.sh`](setup.sh)) — 내 PC 의 docker compose·brew services 대신"),
        code(f"""
# 준비: {setup}  (로그: /content/setup-logs/, 처음 3~5분. 런타임을 새로 열면 다시 실행)
!bash setup.sh {setup}
"""),
    ]
    if files:
        cells.append(md(f"""
## 이 노트북이 쓰는 파일 ({len(files)}개, colab 폴더 안)

Colab 왼쪽 📁 → `drive/MyDrive/colab` 에서 열어 볼 수 있다. 저장소 파일과 같은 내용이다 (생성기가 복사).

| 파일 | 무엇 |
| --- | --- |
{table}
"""))
    return cells


# 파이썬 import 이름 → pip 이름 (버전은 requirements.txt 와 같게. 단 Colab 이 이미 가진 웹 스택은 버전 없이)
PIP = {"openai": "openai>=2.0", "anthropic": "anthropic>=2.14.0", "dotenv": "python-dotenv>=1.2.4",
       "psycopg": "psycopg[binary]>=3.3", "mcp": "mcp>=2.3.0", "langchain": "langchain>=1.5",
       "langchain_openai": "langchain-openai>=1.8", "prometheus_client": "prometheus-client>=0.26",
       "langchain_core": "langchain-core", "fastapi": "fastapi", "uvicorn": "uvicorn", "pydantic": "pydantic",
       "httpx": "httpx", "numpy": "numpy"}
# fastapi 는 버전을 고정하지 않는다: fastapi>=0.165 가 opentelemetry-api>=1.44 를 끌어와
# Colab 의 google-adk(<=1.42.1)와 충돌했다 (2026-12-06 실제 Colab). Colab 에 이미 있는 fastapi 를 그대로 쓴다
EXTRA_IMPORTS = {"00-concepts": {"openai"}, "07-llmops": {"uvicorn"}}  # 07: uvicorn 은 import 가 아니라 명령으로 쓴다


def notebook_imports(name: str) -> set[str]:
    """이 노트북이 쓰는 .py 파일들의 외부 import (표준 라이브러리·로컬 모듈 제외)."""
    local = set()
    mods = set(EXTRA_IMPORTS.get(name, set()))
    for rel in expand(FILES.get(name, [])):
        if rel.endswith(".py"):
            local.add(Path(rel).stem)
            for node in ast.walk(ast.parse((ROOT / rel).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    mods |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    mods.add(node.module.split(".")[0])
    return {m for m in mods - local if m not in sys.stdlib_module_names and m not in {"sentence_transformers"}}


def packages_cell(name: str) -> str:
    mods = sorted(notebook_imports(name))
    unknown = [m for m in mods if m not in PIP]
    assert not unknown, f"{name}: pip 이름을 모르는 import {unknown} → PIP 표에 추가"
    pkgs = " ".join(f'"{PIP[m]}"' for m in mods)
    return f"""
!pip install -q {pkgs}
import importlib
for m in {json.dumps(mods)}:
    mod = importlib.import_module(m)
    print(f"✓ {{m}} {{getattr(mod, '__version__', '')}}")
print("패키지 준비됨")
"""


def expand(patterns: list[str]) -> list[str]:
    """저장소 기준 glob → 파일 목록 (사본 경로 = 저장소 경로)."""
    files: list[str] = []
    for pattern in patterns:
        for path in sorted(ROOT.glob(pattern)):
            rel = str(path.relative_to(ROOT))
            if path.is_file() and "__pycache__" not in rel and rel not in files:
                files.append(rel)
    return files


def describe(rel: str) -> str:
    """파일 한 줄 설명: 파이썬은 docstring 첫 줄, 나머지는 파일 종류."""
    path = ROOT / rel
    if path.suffix == ".py":
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
        return doc.strip().splitlines()[0].replace("|", "/") if doc.strip() else "파이썬 모듈"
    return {".md": "샘플 문서", ".sql": "테이블 스키마", ".jsonl": "질문·평가셋", ".js": "k6 부하 시나리오",
            ".yml": "알림 규칙"}.get(path.suffix, path.suffix)


def footer(paths: list[str], name: str) -> list[dict]:
    args = ", ".join(json.dumps(p) for p in paths)
    return [
        md("""
## 결과

평가 보고서 같은 결과 파일은 이미 **Drive 의 colab 폴더 안**에 저장돼 있다 (런타임을 꺼도 남는다).
아래 셀은 로그까지 한 zip 으로 묶어 내려받는 것 (선택). 숫자는 어느 GPU 에서 쟀는지 함께 적는다.
"""),
        code(f"""
!ollama --version; nvidia-smi --query-gpu=name --format=csv,noheader || true
save_results({args}, name="{name}-results")
"""),
    ]


BROWSER_MD = """
### 브라우저로 보기
Colab 런타임 안의 서버(localhost)는 Colab 이 **https 주소로 대신 열어 준다** (포트 프록시). ngrok 같은 외부 터널은 필요 없다.
- 아래 셀이 주소를 출력하고 링크를 만든다 → 누르면 새 창에 Swagger UI(`/docs`)가 열린다. `@RestController` 를 Swagger 로 열어 보는 것과 같다.
- 이 노트북을 연 **같은 브라우저·같은 구글 계정**에서만 열린다 (남에게 주소를 보내도 안 열림). 런타임이 꺼지면 주소도 끝난다.
- 서버는 다음 셀에서 끄기 전까지 떠 있다.
"""

HELPERS = ("start(", "stop(", "api(", "stream(", "show(", "save_results(")
PREFIX = f'import os, sys; os.chdir(open("{ROOT_FILE}").read())  # Drive 의 colab 폴더로 (세션을 다시 시작해도)\n'
HELPER_IMPORT = 'sys.path.insert(0, os.getcwd()); from nb import start, stop, api, stream, show, save_results\n'


def harden(cells: list[dict]) -> list[dict]:
    """Drive 연결 셀 다음의 코드 셀마다: colab 폴더로 다시 들어가기, 도우미를 쓰면 다시 import.
    (세션 재시작·셀 하나만 다시 실행해도 FileNotFoundError·NameError 가 안 나게)"""
    seen_root = False
    for c in cells:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        if f'open("{ROOT_FILE}", "w")' in src:
            seen_root = True
            continue
        if not seen_root:
            continue
        head = PREFIX + (HELPER_IMPORT if any(h in src for h in HELPERS) else "")
        c["source"] = (head + src).splitlines(keepends=True)
    return cells


def notebook(cells: list[dict]) -> dict:
    return {
        "cells": harden(cells),
        "metadata": {
            "accelerator": "GPU",
            "colab": {"provenance": [], "gpuType": "T4"},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 0,
    }


# ── 00 개념 ────────────────────────────────────────────────────────────
def nb00() -> list[dict]:
    name = "00-concepts"
    return header(name, "00. 개념 — 손으로 확인하기 (토큰·컨텍스트·스트리밍·구조화 출력·임베딩·환각)", [
        "개념 문서(`00-concepts/*.md`)의 말을 자체 LLM 으로 직접 확인한다",
        "토큰 수, 컨텍스트 창이 넘치면 어떻게 되는지, 첫 글자 시간(TTFT), JSON 출력, 임베딩 유사도, 근거 없는 답",
    ], "약 5분 (모델 받기 포함)", f"ollama models={LLM},{EMB}") + [
        md(f"""
## 0. 클라이언트 — OpenAI 호환 API 하나로 다 한다

Ollama(개발)도 vLLM(운영)도 OpenAI 호환 API 를 준다. `base_url` 만 바꾸면 된다 (= JDBC URL 만 바꾸기). → {link('00-concepts/01-1-model-serving.md', '01-1 모델 서빙')}
"""),
        code(f"""
import time, json, math
from openai import OpenAI
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
LLM, EMB = "{LLM}", "{EMB}"
"""),
        md(f"""
## 1. 토큰 — 글자 수가 아니라 토큰 수로 돈(=GPU 시간)과 한도가 정해진다

→ {link('00-concepts/02-token.md', '02 토큰')}. 한국어는 영어보다 같은 뜻에 토큰이 더 든다.
"""),
        code("""
for text in ["환불은 언제 되나요?", "When will I get my refund?"]:
    r = client.chat.completions.create(model=LLM, messages=[{"role": "user", "content": text}], max_tokens=1)
    print(f"{text!r}: 글자 {len(text)}, 입력 토큰 {r.usage.prompt_tokens} (system 템플릿 포함)")
"""),
        md(f"""
## 2. 컨텍스트 창 — 넘치면 에러가 아니라 **조용히 앞부분이 잘린다** (Ollama)

→ {link('00-concepts/03-context-window.md', '03 컨텍스트')}. `setup.sh` 가 내 PC 와 같게 4096 으로 띄웠다. Ollama 고유 API(`/api/chat`)의 `prompt_eval_count` 가 실제로 읽은 토큰 수다.
"""),
        code("""
import urllib.request
def ollama_chat(content, num_ctx=None):
    body = {"model": LLM, "stream": False, "messages": [{"role": "user", "content": content}], "options": {"num_predict": 30}}
    if num_ctx: body["options"]["num_ctx"] = num_ctx
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=600))

secret = "비밀 코드는 RT-77 입니다. "
filler = "배송은 영업일 기준 2~3일 걸립니다. " * 400   # 대략 6~8천 토큰
question = "\\n\\n맨 처음에 알려 준 비밀 코드는 무엇인가요? 코드만 답하세요."
for ctx in (None, 16384):
    r = ollama_chat(secret + filler + question, ctx)
    print(f"num_ctx={ctx or '기본(4096)'}: 읽은 토큰 {r['prompt_eval_count']}, 답: {r['message']['content'].strip()[:60]}")
print("→ 기본값에서는 앞부분(비밀 코드)이 잘려 모르거나 지어낸다. 에러는 없다. 운영에서는 입력 토큰을 재고 경고해야 한다")
"""),
        md(f"""
## 3. 스트리밍 — 사용자는 전체 시간이 아니라 **첫 글자(TTFT)** 를 기다린다

→ {link('00-concepts/06-streaming.md', '06 스트리밍')}
"""),
        code("""
started = time.perf_counter(); first = None; out = []
for chunk in client.chat.completions.create(model=LLM, stream=True,
        messages=[{"role": "user", "content": "환불 절차를 세 줄로 안내해 줘"}]):
    delta = chunk.choices[0].delta.content or ""
    if delta and first is None: first = time.perf_counter() - started
    out.append(delta)
print("".join(out))
print(f"\\n첫 글자 {first:.2f}s · 전체 {time.perf_counter() - started:.2f}s")
"""),
        md(f"""
## 4. 구조화 출력 — JSON 으로 받고, **반드시 검증**한다

→ {link('00-concepts/07-structured-output.md', '07 구조화 출력')}. 모델은 형식을 약속하지 않는다. 받은 쪽(백엔드)이 검증한다 (= `@Valid`).
"""),
        code("""
r = client.chat.completions.create(model=LLM, response_format={"type": "json_object"}, messages=[
    {"role": "system", "content": '문의를 분류해 JSON 으로만 답한다: {"category": "REFUND|SHIPPING|ACCOUNT|OTHER", "urgency": "LOW|HIGH"}'},
    {"role": "user", "content": "물건이 깨져서 왔어요. 당장 환불해 주세요!"}])
raw = r.choices[0].message.content
data = json.loads(raw)
assert data.get("category") in {"REFUND", "SHIPPING", "ACCOUNT", "OTHER"}, f"허용 안 된 값: {data}"
print(raw, "→ 검증 통과")
"""),
        md(f"""
## 5. 임베딩 — 뜻이 비슷하면 벡터가 가깝다

→ {link('00-concepts/08-embedding.md', '08 임베딩')}. 같은 말을 다르게 해도 가깝고, 단어가 겹쳐도 뜻이 다르면 멀다.
"""),
        code("""
def cos(a, b): return sum(x*y for x, y in zip(a, b)) / math.sqrt(sum(x*x for x in a) * sum(y*y for y in b))
q = "돈 언제 돌려받아요?"
docs = ["카드 결제는 환불 승인 후 영업일 기준 3~5일 안에 돌려드립니다.",
        "배송은 영업일 기준 2~3일 걸립니다.",
        "비밀번호를 5회 틀리면 계정이 30분 잠깁니다."]
vecs = [d.embedding for d in client.embeddings.create(model=EMB, input=[q] + docs).data]
print(f"벡터 차원 {len(vecs[0])}")
for d, v in sorted(zip(docs, vecs[1:]), key=lambda x: -cos(vecs[0], x[1])):
    print(f"{cos(vecs[0], v):.3f}  {d}")
"""),
        md(f"""
## 6. 환각 — 근거가 없으면 그럴듯하게 지어낸다

→ {link('00-concepts/05-hallucination.md', '05 환각')}, {link('00-concepts/10-rag.md', '10 RAG')}. 근거 문서를 주고 "없으면 모른다고 하라" 고 하면 달라진다. 그래도 100% 는 아니다 → 검색 단계에서 먼저 거른다 (04).
"""),
        code("""
q = "이 쇼핑몰의 단체 주문 할인율은 몇 퍼센트인가요?"
plain = client.chat.completions.create(model=LLM, messages=[{"role": "user", "content": q}], temperature=0)
grounded = client.chat.completions.create(model=LLM, temperature=0, messages=[
    {"role": "system", "content": "<documents> 안의 내용으로만 답한다. 없으면 '문서에서 찾지 못했습니다' 라고만 답한다."},
    {"role": "user", "content": "<documents>배송은 영업일 기준 2~3일. 3만 원 이상 무료 배송.</documents>\\n" + q}])
print("근거 없이:", plain.choices[0].message.content[:300])
print("\\n근거 주고:", grounded.choices[0].message.content[:300])
"""),
    ] + footer(["/content/setup-logs"], name)


# ── 01 LLM API ─────────────────────────────────────────────────────────
def nb01() -> list[dict]:
    name = "01-llm-api"
    return header(name, "01. LLM API — 자체 LLM 호출, 응답 구조, API 로 감싸기", [
        "사내 LLM 도 HTTP API 하나다: `base_url` 만 바꾸면 된다",
        "응답 구조(choices, finish_reason, usage)와 지연 시간",
        "(선택) Claude API 와 비교 — 키가 있을 때만",
    ], "약 4분", f"ollama models={LLM}") + [
        md(f"""
## 1. 자체 LLM 호출

{link('01-llm-api/05_local_llm.py')} — 원래 PC 에서는 `brew services start ollama` 후 실행하던 것.
"""),
        code("!python 01-llm-api/05_local_llm.py"),
        md("""
## 2. 같은 요청을 몇 번 — 지연은 매번 다르다

운영 지표를 p50·p95 로 보는 이유. 첫 요청은 모델을 GPU 에 올리느라 더 느리다 (cold start).
"""),
        code(f"""
import time
from openai import OpenAI
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
times = []
for i in range(5):
    t = time.perf_counter()
    r = client.chat.completions.create(model="{LLM}", messages=[{{"role": "user", "content": "배송 지연 사과 문장 한 줄"}}], max_tokens=60)
    times.append(time.perf_counter() - t)
    print(f"{{i+1}}회 {{times[-1]:.2f}}s, 출력 토큰 {{r.usage.completion_tokens}}, finish_reason={{r.choices[0].finish_reason}}")
"""),
        md(f"""
## 3. (선택) Claude API 와 비교

{link('01-llm-api/01_basic.py')} ~ `04_multiturn.py` 는 Claude API 예제다 (비교용). **키를 노트북에 붙여 넣지 않는다.**
Colab 왼쪽 🔑(보안 비밀)에 `ANTHROPIC_API_KEY` 를 넣고 이 노트북 접근을 허용했을 때만 돈다. 없으면 건너뛴다.
공공·폐쇄망 기준에서는 외부 API 를 못 쓴다는 것도 같이 기억한다.
"""),
        code("""
try:
    from google.colab import userdata
    os.environ["ANTHROPIC_API_KEY"] = userdata.get("ANTHROPIC_API_KEY")
    have_key = True
except Exception as e:
    have_key = False
    print("키 없음 → Claude 예제는 건너뜀:", type(e).__name__)
if have_key:
    !python 01-llm-api/01_basic.py
    !python 01-llm-api/02_stream.py
    !python 01-llm-api/03_structured.py
"""),
    ] + footer(["/content/setup-logs"], name)


# ── 02 Tool Calling / MCP ─────────────────────────────────────────────
def nb02() -> list[dict]:
    name = "02-tool-calling-mcp"
    return header(name, "02. Tool Calling · MCP — LLM 이 '조회 함수' 를 부르게 하기", [
        "툴 호출 루프: LLM 이 함수 이름·인자를 고르고, **실행은 우리 코드가** 한다",
        "MCP: 툴을 표준 프로토콜로 노출 (클라이언트·서버)",
        "자체 LLM(7B)의 툴 호출 품질과 LangChain 비교",
    ], "약 4분", f"ollama models={LLM}") + [
        md(f"## 1. 툴 호출 루프 — {link('02-tool-calling-mcp/01_tool_loop.py')}"),
        code('!python 02-tool-calling-mcp/01_tool_loop.py "김민수 고객 주문 배송 상태 알려줘"'),
        md(f"## 2. MCP 클라이언트 → MCP 서버 (자식 프로세스) — {link('02-tool-calling-mcp/02_mcp_client.py')}"),
        code("!python 02-tool-calling-mcp/02_mcp_client.py"),
        md(f"## 3. 자체 LLM 이 MCP 툴을 고른다 — {link('02-tool-calling-mcp/03_mcp_local_llm.py')}"),
        code('!python 02-tool-calling-mcp/03_mcp_local_llm.py "처리 안 된 문의 목록 보여줘"'),
        md(f"""
## 4. LangChain 으로 같은 일 — {link('02-tool-calling-mcp/04_langchain_compare.py')}

직접 구현과 무엇이 다른지 (코드 줄 수, 보이는 것/숨는 것). → {link('docs/langchain.md', 'LangChain 은 무엇인가')}
"""),
        code('!python 02-tool-calling-mcp/04_langchain_compare.py "김민수 고객 주문 배송 상태 알려줘"'),
        md("""
## 5. 여러 번 돌려 보기 — 작은 모델의 툴 호출은 흔들린다

같은 질문 3번. 툴 이름·인자가 매번 같은지 본다 (05 에서 "에이전트보다 워크플로" 를 고른 근거).
"""),
        code("""
for i in range(3):
    print(f"===== {i+1}회")
    !python 02-tool-calling-mcp/01_tool_loop.py "이지은 고객 주문 중 배송 중인 것 있어?" 2>&1 | tail -15
"""),
    ] + footer(["/content/setup-logs"], name)


# ── 03 임베딩 / 벡터 DB ───────────────────────────────────────────────
def nb03() -> list[dict]:
    name = "03-embedding-vectordb"
    return header(name, "03. 임베딩 · 벡터 DB — bge-m3 + PostgreSQL pgvector", [
        "문장을 벡터로 (bge-m3, 1024차원), 코사인 유사도",
        "pgvector 에 넣고 SQL 로 검색, **권한 필터는 WHERE 절**에서",
    ], "약 5분 (PostgreSQL·pgvector 설치 포함)", f"ollama models={EMB} pg", gpu=True) + [
        md(f"## 1. 임베딩 — {link('03-embedding-vectordb/01_embedding.py')}"),
        code("!python 03-embedding-vectordb/01_embedding.py"),
        md(f"## 2. 유사도 — {link('03-embedding-vectordb/02_similarity.py')}"),
        code("!python 03-embedding-vectordb/02_similarity.py"),
        md(f"""
## 3. pgvector — {link('03-embedding-vectordb/03_pgvector.py')}

FAQ 를 넣고(스키마는 {link('03-embedding-vectordb/schema.sql', 'schema.sql')}) 질문으로 검색한다.
"""),
        code("!python 03-embedding-vectordb/03_pgvector.py"),
        md("## 4. DB 안을 직접 보기 — 실행 계획에 인덱스가 쓰이나"),
        code("""
!PGPASSWORD=ai psql -h localhost -p 5433 -U ai -d ai_basic -c "\\dt support.*" -c "\\dt rag.*"
!PGPASSWORD=ai psql -h localhost -p 5433 -U ai -d ai_basic -c "SELECT extname, extversion FROM pg_extension"
"""),
    ] + footer(["/content/setup-logs"], name)


# ── 04 RAG ─────────────────────────────────────────────────────────────
def nb04() -> list[dict]:
    name = "04-rag"
    return header(name, "04. RAG — 청킹, 검색, 근거 있는 답, 하이브리드, 한국어 키워드, 리랭커", [
        "문서 → 조각 → 임베딩 → 검색 → LLM 답 + **백엔드가 붙이는 출처**",
        "관련 문서 없으면 LLM 을 안 부른다 (검색 단계에서 먼저 거름)",
        "하이브리드(벡터 + 키워드) RRF, 한국어 키워드 4가지 비교",
        "**리랭커** — Colab GPU 에서 cross-encoder 를 실제로 띄워 비교 (내 PC 에서는 서버가 없어 못 한 것)",
    ], "약 8분 (리랭커 모델 받기 포함)", f"ollama models={LLM},{EMB} pg") + [
        md(f"## 1. 청킹 — {link('04-rag/01_chunking.py')}"),
        code("!python 04-rag/01_chunking.py"),
        md(f"## 2. 문서 등록 — {link('04-rag/02_ingest.py')} (조각 17개)"),
        code("!python 04-rag/02_ingest.py"),
        md(f"## 3. 근거 있는 답 + 출처 — {link('04-rag/03_rag_answer.py')}"),
        code("!python 04-rag/03_rag_answer.py"),
        md(f"## 4. 하이브리드 검색 — {link('04-rag/04_hybrid.py')}"),
        code("!python 04-rag/04_hybrid.py"),
        md(f"""
## 5. 한국어 키워드 검색 4가지 — {link('04-rag/05_korean_keyword.py')}

PC 결과(2026-12-04): 키워드 1위 simple 13/20 → `pg_trgm` 20/20. 같은 숫자가 나오는지 본다 (임베딩이 같으면 같아야 한다).
"""),
        code("!python 04-rag/05_korean_keyword.py"),
        md(f"""
## 6. 리랭커 — Colab 에서 실제로

Ollama 에는 rerank API 가 없다. 여기서는 colab 폴더의 [`rerank_server.py`](rerank_server.py) 로 `BAAI/bge-reranker-v2-m3` 를 GPU 에 띄운다.
04 코드({link('04-rag/reranker.py')})는 Jina 형식 `/v1/rerank` 만 알기 때문에 **서버가 바뀌어도 코드는 그대로**다 (운영은 TEI·vLLM).
"""),
        code("""
!pip install -q sentence-transformers
os.environ.update(RERANK_BASE_URL="http://localhost:8094", RERANK_API="jina", RERANK_MODEL="BAAI/bge-reranker-v2-m3")
start("rerank", "python rerank_server.py", "http://localhost:8094/health", timeout=600)  # 첫 실행은 모델 받기 (약 2GB)
api("POST", "http://localhost:8094/v1/rerank", {"query": "불량품 반품 코드", "documents": ["반품 사유 코드는 불량 RT-07", "배송비 3,000원"]})
show(8094, "/docs")   # 브라우저로 Swagger 열기 (선택)
"""),
        code("!python 04-rag/06_rerank.py"),
        md(f"""
## 7. 문서 점검기 — {link('04-rag/07_lint_docs.py')}

RAG 품질은 문서에서 시작한다. → {link('docs/support-doc-writing.md', '문서 작성 규칙')}
"""),
        code("!python 04-rag/07_lint_docs.py --self-test && python 04-rag/07_lint_docs.py --no-copies   # 09 사본 비교는 저장소에서만"),
        md(f"## 8. API 로 감싸기 — {link('04-rag/app.py')}"),
        code("""
start("rag-app", "uvicorn app:app --app-dir 04-rag --port 8001", "http://localhost:8001/docs")
api("POST", "http://localhost:8001/assistant/ask", {"question": "불량이면 반품 사유 코드는 뭘로 해요?"})
api("POST", "http://localhost:8001/assistant/ask", {"question": "다른 쇼핑몰 배송은 얼마나 걸려요?"})  # 관련 문서 없음 → LLM 안 부름
"""),
        md(BROWSER_MD),
        code('show(8001, "/docs")   # Swagger UI — /assistant/ask 를 "Try it out" 으로 직접 불러 본다'),
        code('stop("rag-app")   # 다 봤으면 끈다'),
    ] + footer(["/content/setup-logs"], name)


# ── 05 Agent ───────────────────────────────────────────────────────────
def nb05() -> list[dict]:
    name = "05-agent"
    return header(name, "05. Agent — 워크플로 vs 에이전트, 돈이 걸린 툴은 사람 승인", [
        "같은 일을 고정 순서(워크플로)와 에이전트(LLM 이 순서 결정)로 — 성공률·시간·토큰 비교",
        "환불 같은 되돌릴 수 없는 툴은 **사람 승인** 후에만, 감사 로그",
    ], "약 6분", f"ollama models={LLM},{EMB} pg") + [
        md("## 0. 규정 문서 등록 (04 와 같은 것)"),
        code("!python 04-rag/02_ingest.py"),
        md(f"## 1. 워크플로 — {link('05-agent/01_workflow.py')}"),
        code("!python 05-agent/01_workflow.py 1"),
        md(f"""
## 2. 에이전트 — {link('05-agent/02_agent.py')}

작은 모델(7B)은 툴 형식 오류·지어낸 인자·미완료가 잦았다 (PC 실측). GPU 에서 몇 번 돌려 흔들림을 본다.
"""),
        code("""
for i in range(3):
    print(f"===== {i+1}회")
    !python 05-agent/02_agent.py 1 2>&1 | tail -25
"""),
        md(f"## 3. 사람 승인 — {link('05-agent/03_human_approval.py')}"),
        code("""
!python 05-agent/03_human_approval.py
!python 05-agent/03_human_approval.py --approve
"""),
    ] + footer(["/content/setup-logs"], name)


# ── 06 평가 / 가드레일 ─────────────────────────────────────────────────
def nb06() -> list[dict]:
    name = "06-eval-guardrail"
    return header(name, "06. 평가 · 가드레일 — 평가셋을 회귀 테스트처럼, 같은 평가 3번(흔들림)", [
        "실제 사고로 만든 평가셋으로 프롬프트 v1 → v3 비교",
        "**같은 평가를 3번** — LLM 은 같은 입력에도 답이 흔들린다 (내 PC 에서 미룬 측정)",
        "입력·출력 가드레일, 간접 인젝션, LLM 채점기",
    ], "약 5분 + 평가 실행 (GPU 에서 버전당 수 분)", f"ollama models={LLM},{EMB} pg") + [
        code("!python 04-rag/02_ingest.py   # 문서 적재"),
        md(f"## 1. 가드레일 규칙 (LLM 없이) — {link('06-eval-guardrail/01_guardrails.py')}"),
        code("!python 06-eval-guardrail/01_guardrails.py"),
        md(f"""
## 2. 평가 — {link('06-eval-guardrail/run_eval.py')}

보고서는 `06-eval-guardrail/reports/` 에 쌓인다. `EVAL_RUN` 을 주면 `eval_v3#runcolab1.json` 처럼 따로 저장해 **저장소의 기존 근거를 덮어쓰지 않는다**.
"""),
        code("""
os.environ["EVAL_RUN"] = "colab1"
!python 06-eval-guardrail/run_eval.py v1
!python 06-eval-guardrail/run_eval.py v3
!python 06-eval-guardrail/run_eval.py compare "eval_v1#runcolab1" "eval_v3#runcolab1"
"""),
        md("""
## 3. 같은 평가 3번 — 흔들림

점수가 회차마다 다르면, 한 번 잰 점수 차이로 "v3 가 낫다" 고 말할 수 없다. 문항별로 몇 번 통과했는지 본다.
"""),
        code("""
for run in ["colab2", "colab3"]:
    os.environ["EVAL_RUN"] = run
    !python 06-eval-guardrail/run_eval.py v3
!ls -la 06-eval-guardrail/reports/
!python 06-eval-guardrail/run_eval.py compare "eval_v3#runcolab1" "eval_v3#runcolab2" "eval_v3#runcolab3"
"""),
        code("""
# 회차별·문항별 통과 비교 — 보고서는 문항 목록 [{id, pass, reasons, elapsed, ...}]
import json, glob, collections
paths = sorted(glob.glob("06-eval-guardrail/reports/eval_v3#runcolab*.json"))
per_q = collections.defaultdict(list)
for path in paths:
    items = json.load(open(path))
    for r in items:
        per_q[r["id"]].append(r["pass"])
    secs = sorted(r.get("elapsed", 0) for r in items)
    print(f"{path.split('/')[-1]}: 통과 {sum(r['pass'] for r in items)}/{len(items)}, 문항 시간 중앙값 {secs[len(secs)//2]:.1f}s")
print("\\n흔들린 문항 (회차마다 결과가 다름):")
for q, results in per_q.items():
    if len(set(results)) > 1:
        print(f"  {q}: {results}")
"""),
        md(f"## 4. 간접 인젝션 — {link('06-eval-guardrail/injection_test.py')}"),
        code("!python 06-eval-guardrail/injection_test.py"),
        md(f"## 5. LLM 채점기 — {link('06-eval-guardrail/judge.py')}"),
        code("!python 06-eval-guardrail/judge.py"),
    ] + footer(["06-eval-guardrail/reports", "/content/setup-logs"], name)


# ── 07 LLMOps ──────────────────────────────────────────────────────────
def nb07() -> list[dict]:
    name = "07-llmops"
    return header(name, "07. LLMOps — 지표, 부하, 장애 훈련, 알림 규칙 테스트, 모델 교체", [
        "계측된 앱의 `/metrics` (요청 결과·TTFT·토큰·단계별 시간)",
        "k6 부하 — **GPU 에서** TTFT p95·검색 p95 가 PC(111s·25.5s)와 얼마나 다른지",
        "장애 훈련: Ollama 를 끄면 앱은? 알림 규칙 단위 테스트(promtool)",
        "모델 교체 평가 (qwen2.5:7b → gemma3:4b)",
    ], "약 6분 + 부하 7분", f"ollama models={LLM},{EMB} pg k6") + [
        code("!python 04-rag/02_ingest.py   # 문서 적재"),
        md(f"## 1. 계측된 앱 — {link('07-llmops/ops_app.py')}"),
        code("""
start("ops-app", "uvicorn ops_app:app --app-dir 07-llmops --port 8002", "http://localhost:8002/health")
api("POST", "http://localhost:8002/assistant/draft", {"question": "불량이면 반품 사유 코드는 뭘로 해요?"})
"""),
        md(BROWSER_MD),
        code("""
show(8002, "/docs")      # Swagger UI
show(8002, "/metrics")   # Prometheus 가 긁어 가는 지표 원문 (새로 고침하면 숫자가 바뀐다)
"""),
        code("!curl -s localhost:8002/metrics | grep -E '^(llm_|rag_|guardrail_)' | head -40"),
        md(f"""
## 2. 부하 — {link('07-llmops/loadtest/k6_draft.js')} (1명 2분 → 3명 3분 …)

PC 기준값: TTFT p95 **111s**, 검색 p95 **25.5s** (LLM·임베딩이 같은 Ollama 에서 줄 섬). GPU 에서 다시 잰다.
"""),
        code("!k6 run 07-llmops/loadtest/k6_draft.js 2>&1 | tail -40"),
        code("""
# 부하 뒤 서버 쪽 지표 — 히스토그램 버킷에서 p95 를 어림 (Prometheus 없이)
import re, urllib.request
text = urllib.request.urlopen("http://localhost:8002/metrics").read().decode()
def p95(metric):
    buckets = [(float(m.group(1)), float(m.group(2))) for m in re.finditer(metric + r'_bucket\\{[^}]*le="([^"+]+)"[^}]*\\} ([0-9.e+]+)', text)]
    if not buckets: return None
    total = max(c for _, c in buckets)
    return next((le for le, c in sorted(buckets) if c >= 0.95 * total), None)
for m in ["llm_ttft_seconds", "llm_request_seconds", "rag_search_seconds"]:
    print(f"{m}: p95 ≤ {p95(m)}s (버킷 경계)")
"""),
        md(f"""
## 3. 장애 훈련 — Ollama 를 끄면?

PC 의 {link('07-llmops/chaos_drill.py')} 는 `brew services stop ollama` 를 쓴다. Colab 에서는 프로세스를 직접 끈다. 기대: 앱은 살아 있고, 초안은 503 + `stage`, `/metrics` 의 `llm_error` 가 오른다.
"""),
        code("""
!pkill -f "ollama serve"; sleep 2
api("GET", "http://localhost:8002/health")
api("POST", "http://localhost:8002/assistant/draft", {"question": "환불은 언제 되나요?"})
!curl -s localhost:8002/metrics | grep 'llm_requests_total'
!bash setup.sh ollama     # 다시 켜기
api("POST", "http://localhost:8002/assistant/draft", {"question": "환불은 언제 되나요?"})
"""),
        md(f"""
## 4. 알림 규칙 단위 테스트 — {link('07-llmops/monitoring/alerts.test.yml')}

알림 규칙도 코드다. `promtool test rules` 로 가짜 시계열을 넣어 "울려야 할 때 울리고, 아닐 때 안 울리는지" 확인 (`NoDocRateHigh` 버그를 잡은 테스트).
"""),
        code("""
!curl -fsSL https://github.com/prometheus/prometheus/releases/download/v3.7.3/prometheus-3.7.3.linux-amd64.tar.gz | tar -xz -C /tmp
!/tmp/prometheus-3.7.3.linux-amd64/promtool check rules 07-llmops/monitoring/alerts.yml
!cd 07-llmops/monitoring && /tmp/prometheus-3.7.3.linux-amd64/promtool test rules alerts.test.yml
"""),
        md(f"""
## 5. 모델 교체 평가 — {link('07-llmops/model-swap.md')}

같은 평가셋을 후보 모델로 돌려 교체 전과 비교한다. 작은 모델이 더 빠르다는 보장도 없다 (PC 실측).
"""),
        code("""
stop("ops-app")
os.environ["EVAL_RUN"] = "colab"
!python 06-eval-guardrail/run_eval.py v3                       # 교체 전 (qwen2.5:7b)
!ollama pull gemma3:4b > /content/setup-logs/pull-gemma3.log 2>&1; ollama list
os.environ["LOCAL_LLM_MODEL"] = "gemma3:4b"
!python 06-eval-guardrail/run_eval.py v3                       # 교체 후보
os.environ["LOCAL_LLM_MODEL"] = "qwen2.5:7b"
!python 06-eval-guardrail/run_eval.py compare "eval_v3#runcolab" "eval_v3@gemma3_4b#runcolab"
"""),
    ] + footer(["06-eval-guardrail/reports", "/content/setup-logs"], name)


# ── 08 통합 ────────────────────────────────────────────────────────────
def nb08() -> list[dict]:
    name = "08-integration"
    return header(name, "08. 통합 서비스 — 검색·MCP·자체 LLM·가드레일·지표 한 벌", [
        "02~07 을 한 서비스로: 문의 → 주문 조회 → 문서 검색 → 초안 → 가드레일 → 지표",
        "권한(역할)에 따라 검색되는 문서가 달라지는 것, 고객용 초안에서 내부 문서 빼기",
        f"언어 무관 설계서 {link('08-integration/DESIGN.md', 'DESIGN.md')} — 09 가 이걸 세 언어로 옮긴다",
    ], "약 5분", f"ollama models={LLM},{EMB} pg") + [
        code("!python 04-rag/02_ingest.py   # 문서 적재"),
        md(f"## 1. 서비스 띄우기 — {link('08-integration/service/main.py')} (PC 에서는 Docker, 여기서는 uvicorn 직접)"),
        code("""
start("svc08", "uvicorn main:app --app-dir 08-integration/service --port 8010", "http://localhost:8010/health")
api("GET", "http://localhost:8010/health")
"""),
        md(BROWSER_MD),
        code("""
show(8010, "/docs")      # Swagger UI — X-Roles 헤더를 바꿔 권한 차이를 직접 본다
show(8010, "/metrics")
"""),
        md("## 2. 문의별 초안 — 1번(주문), 2번(로그인), 3번(단체 주문: 문서 없음 → LLM 안 부름)"),
        code("""
for tid in (1, 2, 3):
    api("POST", f"http://localhost:8010/tickets/{tid}/draft")
"""),
        md("## 3. 권한 — 같은 문의를 admin 으로 (내부 문서가 검색은 되지만 고객 초안 근거에서는 빠져야 한다)"),
        code('api("POST", "http://localhost:8010/tickets/1/draft", headers={"X-Roles": "agent,admin"})'),
        md("## 4. 지표"),
        code("!curl -s localhost:8010/metrics | grep -E '^(llm_|rag_|guardrail_)' | head -30"),
        code('stop("svc08")'),
    ] + footer(["/content/setup-logs"], name)


BUILDERS = {
    "00-concepts": nb00, "01-llm-api": nb01, "02-tool-calling-mcp": nb02, "03-embedding-vectordb": nb03,
    "04-rag": nb04, "05-agent": nb05, "06-eval-guardrail": nb06, "07-llmops": nb07,
    "08-integration": nb08,
}

# 노트북마다 넣을 파일 (저장소 기준 glob). 05~08 은 04·06·02 를 **경로로** 불러 쓰므로 같이 넣는다
RAG = ["04-rag/common.py", "04-rag/chunker.py", "04-rag/retriever.py", "04-rag/schema.sql",
       "04-rag/02_ingest.py", "04-rag/sample_docs/*.md"]
MCP = ["02-tool-calling-mcp/mcp_server/*.py"]
EVAL = ["06-eval-guardrail/guardrails.py", "06-eval-guardrail/pipeline.py", "06-eval-guardrail/eval_set.jsonl"]
FILES = {
    "01-llm-api": ["01-llm-api/*.py"],
    "02-tool-calling-mcp": ["02-tool-calling-mcp/*.py"] + MCP,
    "03-embedding-vectordb": ["03-embedding-vectordb/*.py", "03-embedding-vectordb/schema.sql"],
    "04-rag": ["04-rag/*.py", "04-rag/schema.sql", "04-rag/sample_docs/*.md", "04-rag/keyword_questions.jsonl",
               "06-eval-guardrail/eval_set.jsonl"],
    "05-agent": ["05-agent/*.py"] + RAG + MCP,
    "06-eval-guardrail": ["06-eval-guardrail/*.py", "06-eval-guardrail/eval_set.jsonl"] + RAG,
    "07-llmops": ["07-llmops/ops_app.py", "07-llmops/loadtest/k6_draft.js", "07-llmops/monitoring/alerts.yml",
                  "07-llmops/monitoring/alerts.test.yml", "06-eval-guardrail/run_eval.py"] + EVAL + RAG,
    "08-integration": ["08-integration/service/*.py"] + EVAL + RAG + MCP,
}


def copies() -> list[str]:
    """노트북들이 쓰는 저장소 파일 전체 (colab/ 안에 같은 경로로 복사할 것)."""
    out: list[str] = []
    for patterns in FILES.values():
        for f in expand(patterns):
            if f not in out:
                out.append(f)
    return sorted(out)


def top_dirs() -> list[str]:
    return sorted({f.split("/")[0] for f in copies()})


def check() -> list[str]:
    """colab/ 안 사본이 저장소와 같은지. 다른 것·없는 것·남는 것을 돌려준다."""
    problems = []
    want = set(copies())
    for f in sorted(want):
        dst = HERE / f
        if not dst.exists():
            problems.append(f"없음: colab/{f}")
        elif not filecmp.cmp(ROOT / f, dst, shallow=False):
            problems.append(f"다름: colab/{f}")
    for d in top_dirs():
        for path in (HERE / d).rglob("*"):
            rel = str(path.relative_to(HERE))
            if path.is_file() and "__pycache__" not in rel and rel not in want:
                problems.append(f"남음: colab/{rel}")
    return problems


def sync() -> None:
    """colab/ 안 사본 폴더를 지우고 저장소에서 다시 복사한다 (사본은 손으로 고치지 않는다)."""
    for d in top_dirs():
        shutil.rmtree(HERE / d, ignore_errors=True)
    for f in copies():
        (HERE / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, HERE / f)
    print(f"사본 {len(copies())}개 → colab/{{{','.join(top_dirs())}}}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="사본이 저장소와 같은지만 검사")
    if ap.parse_args().check:
        problems = check()
        print("\n".join(problems) or f"사본 {len(copies())}개 모두 저장소와 같음")
        sys.exit(1 if problems else 0)
    sync()
    for name, build in BUILDERS.items():
        path = HERE / f"{name}.ipynb"
        path.write_text(json.dumps(notebook(build()), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"colab/{name}.ipynb  셀 {len(build())}개")
    assert not check(), check()


if __name__ == "__main__":
    main()
