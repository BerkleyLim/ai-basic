"""헬스체크 (step09, Spring Actuator 의 HealthIndicator + health groups 자리).

- liveness  (`/health/live`) : 프로세스가 살아서 요청을 받나. **의존성을 안 본다** → 실패하면 재시작 대상
- readiness (`/health/ready`, `/health`) : 지금 일을 할 수 있나. LLM·임베딩·DB 를 **실제로** 찔러 본다 → 실패하면 트래픽만 뺀다

왜 나누나: LLM 서버가 죽었을 때 앱을 재시작해도 LLM 은 안 살아난다. liveness 에 LLM 을 넣으면
"LLM 다운 → 앱 재시작 → 기동 중 또 실패 → 재시작" 루프가 돈다 (재시작 루프). 의존성 장애는 readiness 로만.

step10 에서 바꾼 판단: 503(DOWN) 은 **db 만** 만든다. llm·embedding 이 down 이면 200 UP + "degraded": ["llm", ...]
- 부하 때 Ollama 목록 조회가 3초를 넘어 ready 503 이 났는데 앱은 초안을 정상으로 만들고 있었다 (step10 실측)
- LLM 은 모든 인스턴스가 같이 쓴다 → LLM 다운 = 모든 인스턴스 not ready = 로드밸런서가 전부 빼서
  AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유)
- 초안은 어차피 요청마다 503 + stage 로 실패하고, LLM 장애 알림은 지표(llm_error)와 degraded 로 본다

검사 (짧은 타임아웃, **병렬로** — 셋 다 죽어도 3초 남짓에 응답):
- llm       : GET {LLM base-url}/models → 설정 모델이 목록에 있나 (서버는 떴는데 모델을 안 받은 사고: "model not loaded")
- embedding : 같은 방식으로 임베딩 모델 (Ollama 처럼 같은 서버여도 base-url 이 따로라 따로 본다)
- db        : SELECT count(*) FROM support_py.document_chunk. **0 이어도 UP** (문서 미등록은 기능 저하 — 초안이 "찾지 못"
              으로 나갈 뿐 요청은 처리된다. 장애로 보면 문서 등록 전 첫 배포가 영원히 not ready 가 된다) → "ok (chunks=0, 경고: …)"
"""

import asyncio
from collections.abc import Callable

import httpx

from app.common.config import Settings

TIMEOUT = 3.0   # 초. 헬스체크가 느리면 그 자체가 장애 신호. LLM 생성 타임아웃(120초)과 섞지 않는다

COUNT_CHUNKS_SQL = "SELECT count(*) AS n FROM support_py.document_chunk"


REQUIRED_CHECKS = ("db",)   # 이 검사가 down 이면 not ready (트래픽을 뺀다). 나머지는 degraded 로만


def judge(checks: dict[str, str]) -> tuple[bool, dict]:
    """checks → (UP 여부, 응답 본문). 순수 함수."""
    up = all(checks.get(k, "down").startswith("ok") for k in REQUIRED_CHECKS)
    degraded = [k for k, v in checks.items() if k not in REQUIRED_CHECKS and not v.startswith("ok")]
    return up, {"status": "UP" if up else "DOWN", "checks": checks, "degraded": degraded}


def model_listed(model: str, ids: list[str]) -> bool:
    """Ollama 는 태그 없는 이름에 ':latest' 를 붙여 돌려준다 (설정 bge-m3 → 목록 bge-m3:latest)."""
    return model in ids or f"{model}:latest" in ids


class HealthChecker:
    def __init__(self, settings: Settings, count_chunks: Callable[[], int], timeout: float = TIMEOUT):
        # count_chunks: DB 검사 함수 (테스트에서 가짜로). 실제는 dependencies.py 가 connect_timeout 짧은 연결로 만든다
        self._settings = settings
        self._count_chunks = count_chunks
        self._timeout = timeout

    async def readiness(self) -> tuple[bool, dict]:
        """(UP 여부, 응답 본문). 세 검사를 동시에 → 가장 느린 하나만큼 걸린다."""
        s = self._settings
        headers = {"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {}
        async with httpx.AsyncClient(timeout=self._timeout) as http:
            llm, embedding, db = await asyncio.gather(
                self._model(http, s.llm_base_url, s.llm_model, headers),
                self._model(http, s.embedding_base_url, s.embedding_model, {}),
                asyncio.to_thread(self._db),          # psycopg 는 동기 → 스레드 풀에서 (이벤트 루프를 안 막는다)
            )
        return judge({"db": db, "llm": llm, "embedding": embedding})

    @staticmethod
    async def _model(http: httpx.AsyncClient, base_url: str, model: str, headers: dict) -> str:
        try:
            r = await http.get(f"{base_url.rstrip('/')}/models", headers=headers)
            r.raise_for_status()
            ids = [m.get("id", "") for m in r.json().get("data") or []]
        except httpx.HTTPStatusError as e:
            return f"down: HTTP {e.response.status_code}"
        except Exception as e:  # noqa: BLE001 — 연결 거부·타임아웃·JSON 깨짐 모두 "down + 원인 클래스명"
            return f"down: {type(e).__name__}"
        return f"ok ({model})" if model_listed(model, ids) else f"down: model not loaded ({model})"

    def _db(self) -> str:
        try:
            n = self._count_chunks()
        except Exception as e:  # noqa: BLE001
            return f"down: {type(e).__name__}"
        return f"ok (chunks={n})" if n else "ok (chunks=0, 경고: 문서 미등록 → 초안이 '찾지 못' 으로 나감. POST /documents/sample)"
