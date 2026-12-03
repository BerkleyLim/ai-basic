"""문서 등록 API (step06, Spring 의 DocumentController). 검색·초안은 step07.

    POST /documents          한 건 등록 (같은 sourceUri = 교체)            → 201
    GET  /documents          목록 (조각 수, 임베딩 모델)
    POST /documents/sample   앱 안 샘플 4개 등록 (기동 시 자동 등록은 안 한다: 임베딩 서버가 꺼져도 앱은 떠야 하므로)
"""

from fastapi import APIRouter, Depends

from app.dependencies import get_document_service
from app.rag.models import DocumentRequest, DocumentResponse, DocumentSummary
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
