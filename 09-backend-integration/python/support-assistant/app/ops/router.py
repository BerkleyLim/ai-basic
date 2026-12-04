"""운영 엔드포인트 (step09). Spring 은 Actuator 가 만들어 주는 것을 여기선 직접 연다.

| 여기 (Python)      | Spring Actuator                  | 의존성 검사 | 실패 시 |
| GET /health/live   | /actuator/health/liveness        | 안 함       | 재시작 (HEALTHCHECK, k8s livenessProbe) |
| GET /health/ready  | /actuator/health/readiness       | LLM·임베딩·DB | db down 이면 트래픽만 뺌 (k8s readinessProbe). llm·임베딩 down 은 200 + degraded (step10) |
| GET /health        | /actuator/health                 | = ready     | 08 과 같은 경로 (사람·모니터링용) |
| GET /metrics       | /actuator/prometheus             |             | Prometheus 가 긁어 감 |

async def 로 둔다: 헬스체크는 짧고 자주 불린다 → 스레드 풀(40개)을 초안 요청과 나눠 쓰지 않게.
(초안 요청이 스레드 40개를 다 잡고 있어도 /health/live 는 이벤트 루프에서 바로 답한다)
"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from app.dependencies import get_health_checker
from app.ops.health import HealthChecker

router = APIRouter(tags=["ops"])


@router.get("/health/live")
async def live() -> dict:
    return {"status": "UP"}


@router.get("/health/ready")
async def ready(checker: HealthChecker = Depends(get_health_checker)) -> JSONResponse:
    up, body = await checker.readiness()
    return JSONResponse(body, status_code=200 if up else 503)


@router.get("/health")
async def health(checker: HealthChecker = Depends(get_health_checker)) -> JSONResponse:
    return await ready(checker)


@router.get("/metrics")
async def metrics(request: Request) -> Response:
    body, content_type = request.app.state.metrics.render()
    return Response(body, media_type=content_type)
