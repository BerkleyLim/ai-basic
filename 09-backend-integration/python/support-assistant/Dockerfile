# support-assistant (Python · FastAPI) 이미지 — step09
#
#   빌드 컨텍스트 = 이 폴더 (support-assistant). 저장소 루트가 아니다 → 앱 전용 requirements.txt 를 쓴다
#     docker build -t support-assistant-py:step09 .
#   실행 (호스트의 DB :5433, Ollama :11434 를 host.docker.internal 로)
#     docker run --rm -p 8092:8092 support-assistant-py:step09
#
# 패키지: requirements.txt = 루트 requirements.lock.txt 에서 **이 앱에 필요한 것만** 뽑은 것 (36개, 버전은 lock 그대로)
#         다시 만들기: python -m scripts.gen_requirements > requirements.txt
# 베이스: 태그 + 다이제스트 고정 (3.12-slim 은 날마다 바뀔 수 있다. 개발 conda env 와 같은 Python 3.12.16)
# 폐쇄망: 인터넷 PC 에서 빌드 → docker save → 반입 → docker load (docs/python-packages.md)

# ---- 1단계: 패키지 설치 (pip·캐시는 이 단계에만 남는다) ----
FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
# --only-binary: 소스 빌드(컴파일러 필요)로 새지 않게. 휠이 없으면 여기서 실패하는 게 낫다
RUN pip install --prefix=/install --only-binary=:all: -r /tmp/requirements.txt

# ---- 2단계: 실행 이미지 (패키지 + 앱 코드만) ----
FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DATABASE_URL=postgresql://ai:ai@host.docker.internal:5433/ai_basic \
    LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
    EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1
COPY --from=build /install /usr/local

# root 로 돌리지 않는다. UID 고정 = 볼륨 권한을 맞추기 쉽다
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app
WORKDIR /app
# 필요한 것만: 앱 코드 + 샘플 규정 문서 (POST /documents/sample, 가드레일 leak markers 계산). tests·eval·steps 는 안 넣는다
COPY --chown=root:root app/ app/
COPY --chown=root:root docs/ docs/
USER app

EXPOSE 8092
# HEALTHCHECK 는 liveness. readiness(LLM·DB)를 넣으면 Ollama 가 죽었을 때 컨테이너가 unhealthy → 재시작 루프
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8092/health/live', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8092"]
