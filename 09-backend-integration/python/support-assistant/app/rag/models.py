"""문서 등록 API DTO (step06, Spring 의 DocumentDto)."""

from pydantic import BaseModel


class DocumentRequest(BaseModel):
    """POST /documents. 필드를 일부러 전부 선택(None 허용)으로 뒀다:
    빠짐·빈 값·잘못된 accessRole 을 **서비스가 400** 으로 돌려주려고 (Pydantic 이 막으면 FastAPI 기본 422 → Spring 400 과 달라짐)."""
    title: str | None = None
    accessRole: str | None = None    # agent | admin
    sourceUri: str | None = None     # 같은 값으로 다시 보내면 교체 (멱등)
    body: str | None = None          # Markdown ('## ' 섹션 단위로 자른다)


class DocumentResponse(BaseModel):
    id: int
    title: str
    accessRole: str
    chunkCount: int
    embeddingModel: str


class DocumentSummary(BaseModel):
    id: int
    title: str
    accessRole: str
    sourceUri: str
    chunkCount: int
    embeddingModel: str | None     # 조각이 없는 문서는 None (정상 등록이면 생기지 않는다)

    @staticmethod
    def from_row(row: dict) -> "DocumentSummary":
        return DocumentSummary(id=row["id"], title=row["title"], accessRole=row["access_role"],
                               sourceUri=row["source_uri"], chunkCount=row["chunk_count"],
                               embeddingModel=row["embedding_model"])


class SearchResult(BaseModel):
    """step07 GET /documents/search 한 줄. score = RRF 점수 (1/(60+순위) 의 합 — 두 검색 모두 1위면 약 0.0328)."""
    title: str
    section: str
    sourceUri: str
    score: float
