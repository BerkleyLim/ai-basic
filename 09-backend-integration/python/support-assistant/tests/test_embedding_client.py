"""step06: 임베딩 클라이언트 요청 모양·차원 검사·에러 변환. 진짜 Ollama 대신 httpx.MockTransport.

실행: python -m pytest tests/test_embedding_client.py
"""

import json

import httpx
import pytest

from app.ai.errors import EmbeddingDimensionError, EmbeddingServerError, EmbeddingUnavailableError
from app.ai.openai_compatible_embedding import OpenAiCompatibleEmbeddingClient
from app.common.config import Settings

SETTINGS = Settings(database_url="unused", llm_base_url="unused", llm_api_key="", llm_model="unused",
                    llm_max_tokens=1, llm_timeout=1, embedding_base_url="http://emb.test/v1",
                    embedding_model="bge-m3", embedding_dims=3, embedding_timeout=5)


def client(handler) -> OpenAiCompatibleEmbeddingClient:
    return OpenAiCompatibleEmbeddingClient(SETTINGS, transport=httpx.MockTransport(handler))


def test_배치로_한_번에_보내고_index_순서로_돌려준다():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["url"] = str(request.url)
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json={"data": [{"index": 1, "embedding": [0, 0, 1]},
                                                  {"index": 0, "embedding": [1, 0, 0]}]})

    vectors = client(handler).embed(["가", "나"])
    assert sent["url"] == "http://emb.test/v1/embeddings"
    assert sent["body"] == {"model": "bge-m3", "input": ["가", "나"]}
    assert vectors == [[1, 0, 0], [0, 0, 1]]


def test_차원이_설정과_다르면_즉시_예외():
    def handler(request):
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 768}]})

    with pytest.raises(EmbeddingDimensionError, match="768"):
        client(handler).embed(["가"])


def test_서버_다운은_EmbeddingUnavailable():
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(EmbeddingUnavailableError):
        client(handler).embed(["가"])


def test_시간_초과도_EmbeddingUnavailable():
    def handler(request):
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(EmbeddingUnavailableError, match="ReadTimeout"):
        client(handler).embed(["가"])


def test_모델_없음은_EmbeddingServerError():
    def handler(request):
        return httpx.Response(404, json={"error": "model not found"})

    with pytest.raises(EmbeddingServerError) as e:
        client(handler).embed(["가"])
    assert e.value.status_code == 404
