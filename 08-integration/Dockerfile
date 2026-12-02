# 08 통합 서비스 이미지
#   빌드 컨텍스트는 저장소 루트 (02·04·06 코드를 재사용한다)
#   docker compose -f 08-integration/docker-compose.yml build
#
# 패키지는 requirements.lock.txt (정확한 버전) 로 설치 → 개발 PC 에서 돌던 버전과 같다.
# 폐쇄망이면: 인터넷 PC 에서 이 이미지를 빌드 → docker save → 반입 → docker load (docs/python-packages.md)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.lock.txt .
RUN pip install -r requirements.lock.txt

# 필요한 코드만 복사 (학습용 폴더 전체를 넣지 않는다)
COPY 02-tool-calling-mcp/mcp_server/ 02-tool-calling-mcp/mcp_server/
COPY 04-rag/ 04-rag/
COPY 06-eval-guardrail/guardrails.py 06-eval-guardrail/pipeline.py 06-eval-guardrail/
COPY 08-integration/service/ 08-integration/service/

# root 로 돌리지 않는다 (컨테이너 보안 기본)
RUN useradd --create-home app && chown -R app /app
USER app

EXPOSE 8010
HEALTHCHECK --interval=15s --timeout=10s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8010/health', timeout=8).status == 200 else 1)"
CMD ["uvicorn", "main:app", "--app-dir", "08-integration/service", "--host", "0.0.0.0", "--port", "8010"]
