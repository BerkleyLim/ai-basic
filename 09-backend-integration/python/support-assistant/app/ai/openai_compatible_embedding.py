"""자체 임베딩 클라이언트 (step06, Spring 의 OpenAiCompatibleEmbeddingClient).

OpenAI 호환 임베딩 API 하나로 Ollama(개발) / vLLM·TEI(운영):
    POST {base_url}/embeddings   {"model": "bge-m3", "input": ["문장1", "문장2", ...]}
    → {"data": [{"index": 0, "embedding": [...]}, {"index": 1, "embedding": [...]}], "model": ...}

LLM 클라이언트(openai_compatible.py)와 같은 방식: SDK 없이 httpx, 타임아웃은 연결 짧게(5초) / 응답 대기 길게.
"""

import logging
import time

import httpx

from app.ai.embedding_client import EmbeddingClient
from app.ai.errors import EmbeddingDimensionError, EmbeddingServerError, EmbeddingUnavailableError
from app.common.config import Settings

log = logging.getLogger(__name__)


class OpenAiCompatibleEmbeddingClient(EmbeddingClient):

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        # transport: 테스트에서 httpx.MockTransport 를 끼우려고 (네트워크 없이 차원 검사·에러 변환 검증)
        self._settings = settings
        # 연결은 짧게(서버가 죽었으면 5초 안에 503), 응답 대기는 길게(문서 하나의 조각을 한 번에 → 처음엔 모델 로딩까지)
        timeout = httpx.Timeout(connect=5.0, read=settings.embedding_timeout, write=10.0, pool=5.0)
        self._http = httpx.Client(base_url=settings.embedding_base_url, timeout=timeout, transport=transport)

    @property
    def model(self) -> str:
        return self._settings.embedding_model

    def close(self) -> None:
        self._http.close()

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        started = time.perf_counter()
        try:
            response = self._http.post("/embeddings", json={"model": self.model, "input": texts})
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise EmbeddingServerError(e.response.status_code, e.response.text) from e
        except httpx.TransportError as e:
            # ConnectError(서버 다운), ConnectTimeout, ReadTimeout 모두 여기 → 503
            raise EmbeddingUnavailableError(
                f"임베딩 서버 연결 실패: {self._settings.embedding_base_url} ({type(e).__name__})") from e

        data = response.json().get("data") or []
        if len(data) != len(texts):
            raise EmbeddingServerError(502, f"임베딩 개수가 다릅니다: 보낸 문장 {len(texts)}개, 받은 벡터 {len(data)}개")
        # index 순으로 정렬 (OpenAI 규격상 index 가 있다. 없으면 받은 순서 그대로)
        data = sorted(data, key=lambda d: d.get("index", 0))
        vectors = [d["embedding"] for d in data]
        for v in vectors:
            if len(v) != self._settings.embedding_dims:
                # 모델은 바꿨는데 테이블은 vector(1024) 그대로인 사고 → DB 에 넣기 전에 바로 멈춘다
                raise EmbeddingDimensionError(
                    f"임베딩 차원이 설정과 다릅니다: 모델 {self.model} 응답 {len(v)}차원, "
                    f"설정 EMBEDDING_DIMS={self._settings.embedding_dims}. 모델을 바꿨다면 테이블과 전체 재적재가 필요합니다.")
        log.info("embedding model=%s texts=%d dims=%d elapsedMs=%d",
                 self.model, len(texts), len(vectors[0]), (time.perf_counter() - started) * 1000)
        return vectors
