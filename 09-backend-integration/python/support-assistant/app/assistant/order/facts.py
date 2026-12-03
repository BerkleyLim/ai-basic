"""주문 → "사실" 문장 (step04, Spring 의 OrderFacts). **날짜 계산·업무 규칙은 LLM 이 아니라 코드가** 한다.

05 Agent 에서 LLM 은 주문 날짜를 확인하지 않고 "7일 이내" 라고 우겼다 (실제 61일 경과).
그래서 경과일과 규정 적용 결과를 여기서 계산하고, LLM 에는 결과 문장만 넘긴다 → LLM 은 글쓰기만.

규정 (04 sample_docs): 결제 후 7일 넘게 출고 안 되면 배송비 없이 취소 / 단순 변심 환불은 수령 후 7일 /
하자 환불은 수령 후 30일.
오늘 날짜를 인자로 받는 순수 함수 → 단위 테스트에서 날짜를 고정할 수 있다 (python/practice step04 의 실습 대상).
문장은 Spring 판과 글자까지 같다 (같은 주문이면 세 언어가 같은 사실을 LLM 에 넘긴다).
"""

from datetime import date

from app.order.models import OrderResponse, OrderStatus

FREE_CANCEL_DAYS = 7
CHANGE_OF_MIND_DAYS = 7
DEFECT_DAYS = 30

_KOREAN = {
    OrderStatus.PREPARING: "출고 전",
    OrderStatus.DELAYED: "배송 지연",
    OrderStatus.SHIPPING: "배송 중",
    OrderStatus.DELIVERED: "배송 완료",
}


def order_facts(orders: list[OrderResponse], today: date) -> list[str]:
    return [fact(o, today) for o in orders]


def fact(o: OrderResponse, today: date) -> str:
    head = f"주문 {o.orderId} ({o.item} {o.quantity}개, {_KOREAN[o.status]})"
    since_order = (today - o.orderedAt).days          # Java: ChronoUnit.DAYS.between(orderedAt, today)
    match o.status:
        case OrderStatus.PREPARING | OrderStatus.DELAYED:
            if since_order > FREE_CANCEL_DAYS:
                return f"{head}: 결제 후 {since_order}일째 미출고 → 7일이 지나 **배송비 없이 주문 취소 가능**"
            return (f"{head}: 결제 후 {since_order}일째 미출고 → 7일이 지나면 배송비 없이 취소 가능 "
                    f"(아직 {FREE_CANCEL_DAYS - since_order}일 남음)")
        case OrderStatus.SHIPPING:
            return f"{head}: 배송 중 (결제 후 {since_order}일) → 송장 조회 안내"
        case OrderStatus.DELIVERED:
            since_delivery = (today - o.deliveredAt).days
            if since_delivery <= CHANGE_OF_MIND_DAYS:
                return f"{head}: 수령 {since_delivery}일째 → 단순 변심 환불 가능 (7일 이내, 왕복 배송비 고객 부담)"
            if since_delivery <= DEFECT_DAYS:
                return f"{head}: 수령 {since_delivery}일째 → 단순 변심 환불 기간(7일) 지남, **상품 하자면 30일 이내라 환불 가능**"
            return f"{head}: 수령 {since_delivery}일째 → 하자 환불 기간(30일)도 지남, 예외는 담당자 확인 필요"
    raise ValueError(f"알 수 없는 주문 상태: {o.status}")   # Java switch 식은 컴파일러가 빠짐을 잡지만 Python 은 아니다
