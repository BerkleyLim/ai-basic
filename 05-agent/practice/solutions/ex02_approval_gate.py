"""[정답] 실습 2: 승인 게이트 + 업무 규칙은 코드에 (LLM 없이)

배경: 03_human_approval.py 에서 LLM 은 주문 날짜를 확인하지도 않고 "7일 이내" 라고 쓰고 환불을 요청했다.
      → 환불 가능 여부 같은 **업무 규칙은 LLM 판단이 아니라 코드**로. LLM 의 요청은 코드 규칙 → 사람 승인 순서로 통과해야 실행된다.
정답본: 이 파일
할 일: TODO 를 채워서 refund_gate() 가 규칙대로 막고 / 승인 요청하고 / 실행하게 만든다. 아래 자가 점검이 전부 ✅ 면 성공.
정답본: solutions/ex02_approval_gate.py
실행: python 05-agent/practice/solutions/ex02_approval_gate.py
"""

from datetime import date

# 주문 (02 샘플 데이터 + 배송완료일)
ORDERS = {
    1001: {"status": "배송지연", "delivered_at": None, "item": "무선 이어폰"},
    1002: {"status": "배송완료", "delivered_at": date(2026, 10, 2), "item": "충전 케이블"},
    1003: {"status": "배송완료", "delivered_at": date(2026, 11, 29), "item": "노트북 파우치"},
}
TODAY = date(2026, 12, 2)
REFUND_DAYS = 7          # 단순 변심
DEFECT_REFUND_DAYS = 30  # 하자
AUDIT: list[str] = []


def check_rule(order_id: int, reason: str) -> tuple[bool, str]:
    """업무 규칙 (코드). (통과 여부, 이유)"""
    order = ORDERS.get(order_id)
    if order is None:
        return False, "주문 없음"
    if order["delivered_at"] is None:
        return False, "배송 전 — 환불이 아니라 주문 취소 절차"
    days = (TODAY - order["delivered_at"]).days
    limit = DEFECT_REFUND_DAYS if ("불량" in reason or "하자" in reason) else REFUND_DAYS
    if days > limit:
        return False, f"{days}일 경과 (한도 {limit}일)"
    return True, f"{days}일 경과 (한도 {limit}일)"


def refund_gate(order_id: int, reason: str, human_approves: bool) -> str:
    """LLM 이 issue_refund 를 요청했을 때 실행되는 코드. 규칙 → 사람 승인 → 실행"""
    ok, why = check_rule(order_id, reason)
    if not ok:
        AUDIT.append(f"BLOCKED_BY_RULE {order_id} {why}")
        return "거절(규칙): " + why
    if not human_approves:
        AUDIT.append(f"REJECTED_BY_HUMAN {order_id}")
        return "거절(상담원)"
    AUDIT.append(f"REFUNDED {order_id}")
    return "환불 실행"


# ── 자가 점검 ──────────────────────────────────────────────
cases = [
    ((1002, "단순 변심", True), "거절(규칙)"),   # 10/2 배송 → 61일 경과. LLM 은 "7일 이내" 라고 우겼던 그 주문
    ((1001, "단순 변심", True), "거절(규칙)"),   # 아직 배송 전
    ((1003, "단순 변심", False), "거절(상담원)"),  # 3일 경과, 규칙은 통과지만 상담원 거절
    ((1003, "단순 변심", True), "환불 실행"),
    ((9999, "불량", True), "거절(규칙)"),
]
for (oid, reason, human), expected in cases:
    got = refund_gate(oid, reason, human)
    print(("✅" if got.startswith(expected) else "❌"), f"주문 {oid} / {reason} / 상담원 {'승인' if human else '거절'} → {got}")
print("\n감사 로그:", AUDIT)

# 도전: 같은 주문을 두 번 환불 요청하면? (중복 실행 방지 = 멱등성. 실제로는 DB 상태로 막는다)
