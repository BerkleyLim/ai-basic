"""
카오스 훈련 — 일부러 LLM 서버(Ollama)를 내리고, 서비스가 **의도대로** 실패·회복하는지 기록한다

배우는 것
- 장애 때 사용자 응답: 오래 매달리지 않고 **빠르게 503 + 안내 문구** 가 나와야 한다
- 헬스체크(/health) 가 장애를 정확히 보고하나 (llm: down)
- 지표(llm_requests_total{outcome="search_error"|"llm_error"}) 가 올라가서 **알림 규칙이 잡을 수 있나**
- 복구 후 자동으로 정상화되나 (재기동 없이)

준비: ops_app 실행 중 (uvicorn ops_app:app --app-dir 07-llmops --port 8002)
실행: python 07-llmops/chaos_drill.py
주의: Ollama 를 잠깐 멈춘다 → 같은 PC 에서 Ollama 를 쓰는 다른 작업도 그동안 실패한다
"""

import re
import subprocess
import time

import httpx

APP = "http://localhost:8002"


def health() -> tuple[int, dict]:
    r = httpx.get(f"{APP}/health", timeout=10)
    return r.status_code, r.json()


def draft(q: str) -> tuple[int, float, str]:
    t = time.perf_counter()
    r = httpx.post(f"{APP}/assistant/draft", json={"question": q}, timeout=300)
    body = r.json()
    return r.status_code, time.perf_counter() - t, body.get("detail") or body.get("outcome", "")


def error_counts() -> dict:
    text = httpx.get(f"{APP}/metrics", timeout=10).text
    return {m.group(1): float(m.group(2)) for m in re.finditer(r'llm_requests_total\{outcome="(\w+)"\} ([\d.]+)', text)}


def step(title: str) -> None:
    print(f"\n■ {title}")


step("0. 평소 상태")
print("  /health:", health())
before = error_counts()
print("  요청 결과 누계:", before)

step("1. 장애 주입: Ollama 중지")
subprocess.run(["brew", "services", "stop", "ollama"], capture_output=True)
time.sleep(3)
down_at = time.perf_counter()

step("2. 헬스체크는 장애를 알아채나")
print("  /health:", health())

step("3. 사용자 요청은 빨리 실패하나 (오래 매달리면 안 된다)")
code, sec, detail = draft("불량이면 반품 사유 코드는 뭘로 해요?")
print(f"  HTTP {code}, {sec:.2f}s, '{detail}'")

step("4. 지표에 남았나 (알림 규칙 LlmErrors 가 보는 값)")
after = error_counts()
print("  요청 결과 누계:", after)
print("  증가:", {k: after.get(k, 0) - before.get(k, 0) for k in after if after.get(k, 0) != before.get(k, 0)})

step("5. 복구: Ollama 시작 → 앱 재기동 없이 정상화되나")
subprocess.run(["brew", "services", "start", "ollama"], capture_output=True)
for _ in range(60):
    code, h = health()
    if code == 200:
        break
    time.sleep(2)
print(f"  /health: {code} {h}  (장애 지속 {time.perf_counter() - down_at:.0f}s)")
code, sec, detail = draft("요즘 어떤 주식 사면 좋을까요?")  # 임베딩만 쓰는 빠른 요청으로 회복 확인
print(f"  회복 확인 요청: HTTP {code}, {sec:.1f}s, outcome={detail}")
