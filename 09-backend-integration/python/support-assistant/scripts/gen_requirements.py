"""step09: Docker 이미지용 앱 전용 requirements.txt 를 루트 lock 에서 뽑는다.

왜: 루트 requirements.lock.txt 는 저장소 전체(노트북·ML 예제·openai·anthropic …)용 75개다.
    이 앱이 import 하는 건 7개(+ 그 하위 의존성)뿐 → 이미지에 다 넣으면 크고, 취약점 점검 대상도 늘어난다.
어떻게: 아래 TOP_LEVEL 에서 시작해 **지금 conda 환경에 설치된 메타데이터**로 하위 의존성을 따라가고(리눅스 기준 마커),
        버전은 **루트 lock 의 값**을 그대로 쓴다 (lock 에 없으면 멈춘다 = 루트 절차로 먼저 추가해야 한다).
= Gradle 로 치면 "전체 lockfile 에서 이 모듈의 runtimeClasspath 만 뽑기".

실행 (support-assistant 폴더에서):  python -m scripts.gen_requirements > requirements.txt
"""

import re
import sys
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement

ROOT_LOCK = Path(__file__).resolve().parents[4] / "requirements.lock.txt"

# 앱 코드가 직접 import 하는 패키지 (app/ 아래). uvicorn 은 [standard] 없이 — 이미지에는 리로드(watchfiles)·uvloop 이 필요 없다
TOP_LEVEL = ["fastapi", "uvicorn", "httpx", "psycopg[binary]", "pydantic", "mcp", "prometheus-client"]

# 컨테이너는 리눅스. 마커(sys_platform == "win32" 등)를 리눅스 기준으로 평가한다
LINUX = {**default_environment(), "sys_platform": "linux", "platform_system": "Linux", "os_name": "posix"}


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read_lock() -> dict[str, tuple[str, str]]:
    pins = {}
    for line in ROOT_LOCK.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if "==" in line:
            name, version = line.split("==")
            pins[norm(name)] = (name, version)
    return pins


def closure() -> set[str]:
    seen: set[str] = set()
    todo = [Requirement(r) for r in TOP_LEVEL]
    while todo:
        req = todo.pop()
        key = norm(req.name)
        extras = set(req.extras)
        if key in seen and not extras:
            continue
        seen.add(key)
        try:
            dist = distribution(req.name)
        except PackageNotFoundError:
            sys.exit(f"설치 안 됨: {req.name} (conda env ai-basic 확인)")
        for raw in dist.requires or []:
            sub = Requirement(raw)
            if sub.marker is None:
                todo.append(sub)
                continue
            # extra 조건이 붙은 의존성은 요청한 extra 일 때만 (psycopg[binary] → psycopg-binary)
            if any(sub.marker.evaluate({**LINUX, "extra": e}) for e in extras) or sub.marker.evaluate({**LINUX, "extra": ""}):
                todo.append(sub)
    return seen


def main() -> None:
    pins = read_lock()
    names = sorted(closure())
    missing = [n for n in names if n not in pins]
    if missing:
        sys.exit(f"루트 lock 에 없는 패키지: {missing} → docs/python-packages.md 절차로 lock 을 먼저 다시 만든다")
    print("# support-assistant (Python) 이미지 전용 — 자동 생성, 손으로 고치지 않는다")
    print("# 생성: python -m scripts.gen_requirements > requirements.txt  (버전은 루트 requirements.lock.txt 그대로)")
    print(f"# 직접 쓰는 것: {', '.join(TOP_LEVEL)}  → 하위 의존성 포함 {len(names)}개 (루트 lock 은 {len(pins)}개)")
    for n in names:
        name, version = pins[n]
        print(f"{name}=={version}")


if __name__ == "__main__":
    main()
