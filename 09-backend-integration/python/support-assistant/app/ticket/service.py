"""문의 서비스 (Spring 의 TicketService). AI 를 전혀 모른다 — assistant/ 가 이걸 **호출만** 한다.

트랜잭션:
  - 조회: 연결 열고 SELECT 하나 → 바로 닫기 (@Transactional(readOnly = true) 자리)
  - 쓰기: `with conn.transaction():` (@Transactional 자리. 블록을 정상으로 빠져나가면 COMMIT, 예외면 ROLLBACK)
"""

from app.common.db import Database
from app.common.errors import NotFoundError
from app.ticket import repository
from app.ticket.models import AnswerRequest, CreateTicketRequest, TicketResponse


class TicketService:
    def __init__(self, db: Database):
        self._db = db

    def find_all(self) -> list[TicketResponse]:
        with self._db.connection() as conn:
            return [TicketResponse.from_row(r) for r in repository.find_all(conn)]

    def get(self, ticket_id: int) -> TicketResponse:
        with self._db.connection() as conn:
            row = repository.find_by_id(conn, ticket_id)
        if row is None:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TicketResponse.from_row(row)

    def create(self, req: CreateTicketRequest) -> TicketResponse:
        with self._db.connection() as conn, conn.transaction():
            return TicketResponse.from_row(repository.insert(conn, req.customerName, req.title, req.content))

    def answer(self, ticket_id: int, req: AnswerRequest) -> TicketResponse:
        with self._db.connection() as conn, conn.transaction():
            row = repository.update_answer(conn, ticket_id, req.answer)
        if row is None:
            raise NotFoundError(f"문의를 찾을 수 없습니다. id={ticket_id}")
        return TicketResponse.from_row(row)
