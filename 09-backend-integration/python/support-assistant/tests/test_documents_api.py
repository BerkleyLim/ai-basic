"""step06: 문서 등록 서비스의 순서(임베딩 → 트랜잭션)와 API 상태 코드. DB·임베딩 서버 없이 가짜로.

실행: python -m pytest tests/test_documents_api.py
"""

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.ai.embedding_client import EmbeddingClient
from app.ai.errors import EmbeddingUnavailableError
from app.dependencies import get_document_service
from app.main import app
from app.rag import repository
from app.rag.models import DocumentRequest
from app.rag.service import DocumentService


class FakeEmbedding(EmbeddingClient):
    def __init__(self, events: list[str], error: Exception | None = None):
        self.events, self.error = events, error

    @property
    def model(self) -> str:
        return "fake-emb"

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.events.append(f"embed:{len(texts)}")
        if self.error:
            raise self.error
        return [[0.0] * 1024 for _ in texts]


class FakeTransaction:
    def __init__(self, events):
        self.events = events

    def __enter__(self):
        self.events.append("begin")

    def __exit__(self, *exc):
        self.events.append("commit" if exc[0] is None else "rollback")


class FakeConn:
    def __init__(self, events):
        self.events = events

    def transaction(self):
        return FakeTransaction(self.events)


class FakeDb:
    """연결을 언제 열었는지만 기록한다 (Database 와 같은 connection() 모양)."""
    def __init__(self, events):
        self.events = events

    @contextmanager
    def connection(self):
        self.events.append("connect")
        yield FakeConn(self.events)
        self.events.append("close")


@pytest.fixture
def saved(monkeypatch):
    calls = []

    def fake_replace(conn, doc, chunks, vectors, model):
        conn.events.append(f"replace:{len(chunks)}")
        calls.append((doc, chunks, vectors, model))
        return 7

    monkeypatch.setattr(repository, "replace", fake_replace)
    return calls


REQUEST = DocumentRequest(title="FAQ", accessRole="agent", sourceUri="faq/1", body="## 질문\n답변")


def test_임베딩은_트랜잭션_밖에서_먼저(saved):
    events: list[str] = []
    r = DocumentService(FakeDb(events), FakeEmbedding(events)).register(REQUEST)
    assert events == ["embed:1", "connect", "begin", "replace:1", "commit", "close"]
    assert (r.id, r.chunkCount, r.embeddingModel) == (7, 1, "fake-emb")
    assert saved[0][1][0].content == "[FAQ > 질문]\n답변"


def test_임베딩이_실패하면_DB_에_손대지_않는다(saved):
    events: list[str] = []
    service = DocumentService(FakeDb(events), FakeEmbedding(events, EmbeddingUnavailableError("down")))
    with pytest.raises(EmbeddingUnavailableError):
        service.register(REQUEST)
    assert events == ["embed:1"]          # 연결도 안 열었다 → 이전 버전 그대로
    assert saved == []


# ---- API (Depends 를 가짜로) ----

def api(embedding: EmbeddingClient) -> TestClient:
    app.dependency_overrides[get_document_service] = lambda: DocumentService(FakeDb([]), embedding)
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


@pytest.mark.parametrize("body", [
    {"title": "FAQ", "accessRole": "agent", "sourceUri": "faq/1", "body": "  "},     # 빈 본문
    {"title": "FAQ", "accessRole": "agent", "sourceUri": "faq/1"},                   # 본문 없음
    {"title": "FAQ", "accessRole": "guest", "sourceUri": "faq/1", "body": "## a\nb"},  # 없는 권한
    {"title": " ", "accessRole": "admin", "sourceUri": "faq/1", "body": "## a\nb"},    # 빈 제목
    {"title": "FAQ", "accessRole": "agent", "sourceUri": "faq/1", "body": "# 제목만"},   # 등록할 조각 없음
])
def test_잘못된_요청은_400_ProblemDetail(body):
    r = api(FakeEmbedding([])).post("/documents", json=body)
    assert r.status_code == 400
    assert r.headers["content-type"] == "application/problem+json"


def test_등록_201(saved):
    r = api(FakeEmbedding([])).post("/documents", json=REQUEST.model_dump())
    assert r.status_code == 201
    assert r.json() == {"id": 7, "title": "FAQ", "accessRole": "agent", "chunkCount": 1, "embeddingModel": "fake-emb"}


def test_임베딩_서버_다운은_503_stage_embedding(saved):
    r = api(FakeEmbedding([], EmbeddingUnavailableError("down"))).post("/documents", json=REQUEST.model_dump())
    assert r.status_code == 503
    assert r.json()["stage"] == "embedding"
    assert saved == []
