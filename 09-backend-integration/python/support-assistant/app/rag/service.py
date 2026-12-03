"""문서 등록 (step06, Spring 의 DocumentIngestService). 순서가 핵심:

  1. 청킹    — 메모리 (순수 함수)
  2. 임베딩  — 외부 호출, **DB 연결 없이** (문서 하나의 조각을 한 번에. 처음엔 모델 로딩으로 수 초~수십 초)
  3. 저장    — 짧은 트랜잭션 하나: 같은 source_uri 문서 삭제 → document + chunks insert (= 재등록은 교체, 멱등)

임베딩이 실패하면 3 으로 가지 않는다 → DB 는 이전 버전 그대로 (반쯤 바뀐 문서가 검색되는 일이 없다).
Spring 은 @Transactional 안에서 임베딩을 부르는 실수를 막으려고 TransactionTemplate 으로 경계를 드러냈다.
Python 은 `with conn.transaction():` 블록이 곧 경계라 원래부터 보인다.
"""

import logging
import time
from pathlib import Path

from app.ai.embedding_client import EmbeddingClient
from app.common.db import Database
from app.common.errors import BadRequestError
from app.rag import repository
from app.rag.chunker import Document, chunk_document, load_markdown
from app.rag.models import DocumentRequest, DocumentResponse, DocumentSummary

log = logging.getLogger(__name__)

# 앱 안 샘플 문서 (04-rag/sample_docs 를 복사). 앱이 저장소의 다른 폴더에 의존하지 않게
DOCS_DIR = Path(__file__).resolve().parents[2] / "docs"
ACCESS_ROLES = ("agent", "admin")


class DocumentService:
    def __init__(self, db: Database, embedding: EmbeddingClient, docs_dir: Path = DOCS_DIR,
                 max_chars: int = 300, overlap: int = 50):
        self._db = db
        self._embedding = embedding
        self._docs_dir = docs_dir
        self._max_chars = max_chars
        self._overlap = overlap

    def register(self, request: DocumentRequest) -> DocumentResponse:
        return self._ingest(self._validate(request))

    def find_all(self) -> list[DocumentSummary]:
        with self._db.connection() as conn:
            return [DocumentSummary.from_row(r) for r in repository.find_all(conn)]

    def register_samples(self) -> list[DocumentSummary]:
        """앱 안 docs/*.md 4개를 등록 (재등록 = 교체). 문서마다 임베딩 → 트랜잭션 (원본 02_ingest.py 와 같은 단위)."""
        docs = [load_markdown(p) for p in sorted(self._docs_dir.glob("*.md"))]
        for doc in docs:
            self._ingest(doc)
        with self._db.connection() as conn:
            return [DocumentSummary.from_row(r) for r in repository.find_by_source_uris(conn, [d.source_uri for d in docs])]

    # ---- 내부 ----

    def _ingest(self, doc: Document) -> DocumentResponse:
        chunks = chunk_document(doc, self._max_chars, self._overlap)                    # 1. 메모리
        if not chunks:
            raise BadRequestError("등록할 내용이 없습니다 (제목 줄만 있거나 본문이 비었습니다).")
        started = time.perf_counter()
        vectors = self._embedding.embed([c.content for c in chunks])                  # 2. DB 연결 없이
        embed_ms = (time.perf_counter() - started) * 1000
        model = self._embedding.model
        with self._db.connection() as conn, conn.transaction():                       # 3. 짧은 트랜잭션
            doc_id = repository.replace(conn, doc, chunks, vectors, model)
        log.info("document ingested id=%s source=%s role=%s chunks=%d model=%s embedMs=%d",
                 doc_id, doc.source_uri, doc.access_role, len(chunks), model, embed_ms)
        return DocumentResponse(id=doc_id, title=doc.title, accessRole=doc.access_role,
                                chunkCount=len(chunks), embeddingModel=model)

    @staticmethod
    def _validate(r: DocumentRequest) -> Document:
        # Spring 의 @NotBlank / @Pattern 자리. 400 으로 돌려준다 (FastAPI 기본 422 대신)
        if not (r.title or "").strip():
            raise BadRequestError("title 은 비어 있을 수 없습니다.")
        if r.accessRole not in ACCESS_ROLES:
            raise BadRequestError("accessRole 은 agent 또는 admin 이어야 합니다.")
        if not (r.sourceUri or "").strip():
            raise BadRequestError("sourceUri 는 비어 있을 수 없습니다.")
        if not (r.body or "").strip():
            raise BadRequestError("body 는 비어 있을 수 없습니다.")
        return Document(title=r.title.strip(), access_role=r.accessRole, source_uri=r.sourceUri.strip(), body=r.body)
