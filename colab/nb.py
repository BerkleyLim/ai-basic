"""Colab 노트북 공용 도우미 — 서버를 백그라운드로 띄우고, API 를 부르고, 결과를 내려받는다.

노트북에서:
    import sys; sys.path.insert(0, "colab")
    from nb import start, api, stream, stop, show, save_results
"""

import json
import os
import shutil
import signal
import subprocess
import time
import urllib.error
import urllib.request

LOG_DIR = "/content/setup-logs"
_procs: dict[str, subprocess.Popen] = {}


def start(name: str, cmd: str, ready_url: str, cwd: str | None = None, timeout: int = 180,
          env: dict | None = None) -> subprocess.Popen:
    """cmd 를 백그라운드로 띄우고 ready_url 이 200 을 줄 때까지 기다린다 (docker compose up --wait 역할).
    이미 같은 이름으로 떠 있으면 먼저 끈다. 로그: /content/setup-logs/{name}.log"""
    stop(name)
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = f"{LOG_DIR}/{name}.log"
    proc = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=open(log_path, "w"), stderr=subprocess.STDOUT,
                            env={**os.environ, **(env or {})}, start_new_session=True)
    _procs[name] = proc
    started = time.time()
    while time.time() - started < timeout:
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(ready_url, timeout=3) as r:
                if r.status == 200:
                    print(f"✓ {name} 준비 ({time.time() - started:.0f}초) — {ready_url}, 로그 {log_path}")
                    return proc
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(1)
    print(open(log_path, encoding="utf-8", errors="replace").read()[-4000:])
    raise RuntimeError(f"{name} 가 {timeout}초 안에 준비되지 않음 (위 로그 끝부분 확인)")


def stop(name: str) -> None:
    """start 로 띄운 프로세스를 끈다 (자식 프로세스까지)."""
    proc = _procs.pop(name, None)
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)


def api(method: str, url: str, body: dict | None = None, headers: dict | None = None, timeout: float = 600,
        show: bool = True):
    """HTTP 호출 + 한글 그대로 예쁘게 출력 (curl | python -m json.tool 역할). (상태 코드, 응답 JSON) 을 돌려준다."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:  # 4xx·5xx 도 본문(Problem Details)을 보여 준다
        status, raw = e.code, e.read()
    elapsed = time.perf_counter() - started
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = raw.decode(errors="replace")
    if show:
        print(f"{method} {url} → {status} ({elapsed:.1f}s)")
        print(json.dumps(payload, ensure_ascii=False, indent=2) if not isinstance(payload, str) else payload[:3000])
    return status, payload


def stream(url: str, body: dict | None = None, headers: dict | None = None, timeout: float = 600) -> None:
    """SSE 스트림을 받아 토큰을 이어 붙여 보여 주고, 첫 글자까지 시간(TTFT)을 잰다."""
    req = urllib.request.Request(url, data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream",
                                          **(headers or {})})
    started = time.perf_counter()
    first = None
    event, data = "message", []

    def dispatch() -> None:
        nonlocal first
        if not data:
            return
        text = "\n".join(data)  # SSE: 한 이벤트의 data 줄 여러 개는 줄바꿈으로 잇는다
        if event == "token":
            if first is None:
                first = time.perf_counter() - started
            print(text, end="", flush=True)
        else:
            print(f"\n[{event}] {text[:1500]}")

    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8").rstrip("\r\n")
            if line == "":  # 빈 줄 = 이벤트 하나 끝
                dispatch()
                event, data = "message", []
            elif line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].removeprefix(" "))
        dispatch()
    total = time.perf_counter() - started
    ttft = f"{first:.1f}s" if first is not None else "토큰 없음"
    print(f"\n— 첫 글자 {ttft}, 전체 {total:.1f}s")


def show(port: int, path: str = "/docs") -> str | None:
    """Colab 에서 띄운 서버를 내 브라우저로 본다 (Colab 포트 프록시 → https 주소, 내 구글 계정으로만 열림).
    ngrok 같은 외부 터널 필요 없음. 런타임이 꺼지면 주소도 끝난다."""
    try:
        from google.colab import output
        from google.colab.output import eval_js
    except ImportError:  # Colab 이 아니면 (내 PC) 그냥 localhost
        url = f"http://localhost:{port}{path}"
        print(f"열기 → {url}")
        return url
    url = eval_js(f"google.colab.kernel.proxyPort({port})").rstrip("/") + path
    print(f"열기 → {url}\n  (같은 브라우저·같은 구글 계정에서만 열린다. 아래 링크를 눌러도 된다)")
    output.serve_kernel_port_as_window(port, path=path, anchor_text=f"localhost:{port}{path} 새 창으로 열기")
    return url


def save_results(*paths: str, name: str = "results") -> None:
    """결과 파일·폴더를 zip 으로 묶어 내려받는다. Colab 런타임은 끄면 사라진다 → 저장소에 남길 것은 꼭 받는다."""
    stage = f"/content/{name}"
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    for p in paths:
        if not os.path.exists(p):
            print(f"  (없음, 건너뜀) {p}")
            continue
        target = os.path.join(stage, p.strip("/").replace("/", "__"))
        (shutil.copytree if os.path.isdir(p) else shutil.copy2)(p, target)
        print(f"  + {p}")
    archive = shutil.make_archive(stage, "zip", stage)
    print(f"→ {archive}")
    try:
        from google.colab import files  # Colab 에서만
        files.download(archive)
    except ImportError:
        print("Colab 이 아니라서 내려받기 창은 안 뜬다. 위 경로에서 가져간다.")
