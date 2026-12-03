"""문서 등록 API (step06, Spring 의 DocumentController). 검색·초안은 step07.

    POST /documents          한 건 등록 (같은 sourceUri = 교체)            → 201
    GET  /documents          목록 (조각 수, 임베딩 모델)
    POST /documents/sample   앱 안 샘플 4개 등록 (기동 시 자동 등록은 안 한다: 임베딩 서버가 꺼져도 앱은 떠야 하므로)
    GET  /documents/search   step07: 검색 품질 확인용 (고객용 화면 API 아님). 권한 = X-User-Role 헤더 (기본 agent)
"""

from fastapi import APIRouter, Depends, Query

from app.common.errors import BadRequestError
from app.common.roles import readable_roles, user_role
from app.dependencies import get_document_service, get_retriever
from app.rag.models import DocumentRequest, DocumentResponse, DocumentSummary, SearchResult
from app.rag.retriever import Retriever
from app.rag.service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=201)
def register(request: DocumentRequest, service: DocumentService = Depends(get_document_service)) -> DocumentResponse:
    return service.register(request)


@router.get("")
def list_documents(service: DocumentService = Depends(get_document_service)) -> list[DocumentSummary]:
    return service.find_all()


@router.post("/sample")
def register_samples(service: DocumentService = Depends(get_document_service)) -> list[DocumentSummary]:
    return service.register_samples()


@router.get("/search")
def search(q: str = "", k: int = Query(default=4, ge=1, le=20), role: str = Depends(user_role),
           retriever: Retriever = Depends(get_retriever)) -> list[SearchResult]:
    """step07: 하이브리드 검색 결과를 그대로 본다 (RRF 점수). 초안이 이상할 때 "검색이 문제인가, LLM 이 문제인가" 를 가르는 용도.
    agent 는 공개 문서만, admin 은 공개 + 내부. 필터는 SQL 안에서 (Retriever)."""
    if not q.strip():
        raise BadRequestError("q 는 비어 있을 수 없습니다.")
    hits = retriever.hybrid_search(q.strip(), readable_roles(role), k)
    return [SearchResult(title=h.title, section=h.section, sourceUri=h.source_uri, score=h.score) for h in hits]
