"""step00: AI 없는 "기존 서비스" API (Spring 의 TicketController).

APIRouter = @RestController + @RequestMapping("/tickets").
Depends(get_ticket_service) = 생성자 주입 (@RequiredArgsConstructor). 테스트에서 app.dependency_overrides 로 바꿔 끼울 수 있다.

`def` (async 아님) 로 쓴 이유: psycopg 동기 드라이버를 쓰므로. FastAPI 는 일반 def 핸들러를
**스레드 풀**에서 돌린다 (Tomcat 워커 스레드와 같은 그림). async def 안에서 동기 DB 호출을 하면 이벤트 루프가 멈춘다.
"""

from fastapi import APIRouter, Depends, status

from app.dependencies import get_ticket_service
from app.ticket.models import AnswerRequest, CreateTicketRequest, TicketResponse
from app.ticket.service import TicketService

router = APIRouter(prefix="/tickets", tags=["ticket"])


@router.get("")
def find_all(service: TicketService = Depends(get_ticket_service)) -> list[TicketResponse]:
    return service.find_all()


@router.get("/{ticket_id}")
def get(ticket_id: int, service: TicketService = Depends(get_ticket_service)) -> TicketResponse:
    return service.get(ticket_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create(req: CreateTicketRequest, service: TicketService = Depends(get_ticket_service)) -> TicketResponse:
    return service.create(req)


@router.post("/{ticket_id}/answer")
def answer(ticket_id: int, req: AnswerRequest, service: TicketService = Depends(get_ticket_service)) -> TicketResponse:
    """상담원이 (AI 초안을 검토/수정한 뒤) 최종 답변을 등록"""
    return service.answer(ticket_id, req)
