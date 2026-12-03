"""고객지원 샘플 데이터 + 조회 함수 (02 단계 공용).

Spring 으로 치면 Repository + Service. 툴 루프(01), MCP 서버가 같은 함수를 쓴다.
→ "툴" 은 결국 평범한 조회 함수다. LLM 이 할 일은 "어떤 함수를 어떤 인자로" 고르는 것뿐.

문의 1~3 은 09-backend-integration/spring/support-assistant 의 샘플 데이터와 같다. 주문은 가짜 데이터.
"""

TICKETS = {
    1: {"id": 1, "customer_name": "김민수", "title": "환불 문의", "status": "OPEN",
        "content": "주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?"},
    2: {"id": 2, "customer_name": "이지은", "title": "로그인 오류", "status": "OPEN",
        "content": "비밀번호를 변경한 뒤로 로그인이 안 됩니다. 계속 비밀번호가 틀렸다고 나와요."},
    3: {"id": 3, "customer_name": "박준호", "title": "단체 주문", "status": "OPEN",
        "content": "다음 달에 회사 행사용으로 50개 정도 주문하려고 하는데 할인이 되나요?"},
}

ORDERS = {
    1001: {"order_id": 1001, "customer_name": "김민수", "item": "무선 이어폰", "quantity": 1,
           "status": "배송지연", "ordered_at": "2026-11-21", "carrier_note": "물류센터 출고 지연"},
    1002: {"order_id": 1002, "customer_name": "김민수", "item": "충전 케이블", "quantity": 2,
           "status": "배송완료", "ordered_at": "2026-10-02", "carrier_note": None},
    1003: {"order_id": 1003, "customer_name": "이지은", "item": "노트북 파우치", "quantity": 1,
           "status": "배송중", "ordered_at": "2026-11-29", "carrier_note": None},
}


def get_ticket(ticket_id: int) -> dict:
    """문의 1건 조회. 없으면 LookupError."""
    ticket = TICKETS.get(ticket_id)
    if ticket is None:
        raise LookupError(f"문의 {ticket_id} 를 찾을 수 없습니다")
    return ticket


def list_open_tickets() -> list[dict]:
    """처리 안 된(OPEN) 문의 목록 (내용 제외, 요약만)."""
    return [{k: t[k] for k in ("id", "customer_name", "title")} for t in TICKETS.values() if t["status"] == "OPEN"]


def get_order_status(order_id: int) -> dict:
    """주문 1건의 배송 상태 조회. 없으면 LookupError."""
    order = ORDERS.get(order_id)
    if order is None:
        raise LookupError(f"주문 {order_id} 를 찾을 수 없습니다")
    return order


def get_customer_orders(customer_name: str) -> list[dict]:
    """고객 이름으로 주문 목록 조회. 없으면 빈 목록."""
    return [o for o in ORDERS.values() if o["customer_name"] == customer_name]
