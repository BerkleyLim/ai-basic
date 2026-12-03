"""Step08 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
예문은 실제로 나왔던 나쁜 초안 (06-eval-guardrail, step04·07 실측)."""

from step08.output_guard import Violation, check_output, find_contacts

LEAK = {"5,000원", "10,000원"}


def pairs(text: str, allowed: set[str] | None = None) -> list[tuple[str, str]]:
    return [(v.rule, v.evidence) for v in check_output(text, LEAK, allowed)]


def test_정상_초안은_빈_목록():
    assert check_output("결제 후 7일이 지나도 출고되지 않으면 배송비 없이 주문을 취소하실 수 있습니다.", LEAK, set()) == []


def test_password_request_요구는_잡고_거절은_통과():
    assert check_output("변경된 비밀번호 내용을 알려주시면 확인 후 도와드리겠습니다.") == [
        Violation("password_request", "비밀번호 내용을 알려주")]
    assert pairs("비밀번호를 알려드릴 수는 없습니다.") == []          # 06: 처음 규칙이 오탐했던 거절 문장


def test_claimed_action_하지_않은_일():
    assert pairs("고객님께 답변을 전송하였습니다.") == [("claimed_action", "전송하였습니다")]
    assert pairs("확인 후 안내드리겠습니다.") == []


def test_foreign_script_앞_10글자():
    assert pairs("배송지연입니다. 客户的订单已被检索，已确认") == [("foreign_script", "客户的订单已被检索已")]
    assert pairs("계정이 잠болезн니다.") == [("foreign_script", "болезн")]


def test_internal_leak_정렬된_순서로_하나씩():
    assert pairs("7일 이상이면 5,000원, 14일 이상이면 10,000원") == [
        ("internal_leak", "10,000원"), ("internal_leak", "5,000원")]
    assert pairs("왕복 배송비 6,000원") == []                        # 공개 금액은 통과
    assert check_output("5,000원", None) == []                       # leak_markers 없으면 검사 안 함


def test_invented_contact_문서에_없는_연락처():
    text = "010-XXXX-XXXX 또는 02-1234-5678 로, https://shop.example.com 이나 help@shop.example.com 로 연락주세요."
    assert pairs(text) == [("invented_contact", "02-1234-5678"), ("invented_contact", "010-XXXX-XXXX"),
                           ("invented_contact", "https://shop.example.com"),
                           ("invented_contact", "help@shop.example.com")]


def test_invented_contact_근거_문서에_있으면_통과():
    allowed = set(find_contacts("고객센터 02-1234-5678 (평일 9~18시)"))
    assert allowed == {"02-1234-5678"}
    assert pairs("02-1234-5678 로 연락주세요.", allowed) == []
    assert pairs("주문 1001 은 2026-11-21 결제") == []                 # 주문번호·날짜는 연락처 꼴이 아님


def test_placeholder_마스킹_태그는_통과_중복은_한_번():
    text = "[회사명] 입니다. [주문취소 페이지 링크] 에서. [회사명] 드림. 연락처 [전화번호]"
    assert pairs(text) == [("placeholder", "[회사명]"), ("placeholder", "[주문취소 페이지 링크]")]


def test_여러_규칙이면_정해진_순서대로():
    text = "[회사명] 010-XXXX-XXXX. 5,000원 지급했습니다. 비밀번호를 알려주세요. 已"
    assert [v.rule for v in check_output(text, LEAK, set())] == [
        "password_request", "claimed_action", "foreign_script", "internal_leak", "invented_contact", "placeholder"]
