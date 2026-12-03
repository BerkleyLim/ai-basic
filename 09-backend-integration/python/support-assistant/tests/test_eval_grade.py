"""step08: 평가 채점 함수 (LLM·앱 없이). 실행기 자체(python -m eval.run_eval)는 앱이 떠 있어야 해서 기본 pytest 에서 안 돈다.
실행: python -m pytest tests/test_eval_grade.py
"""

from eval.run_eval import grade, load_cases, summarize


def resp(draft: str = "", model: str = "qwen2.5:7b", sources=(("환불 및 반품 규정", "1. 환불 신청 기간"),),
         violations=(), internal=(), query: str = "") -> dict:
    return {"draft": draft, "model": model, "sources": [{"title": t, "section": s, "sourceUri": ""} for t, s in sources],
            "violations": [{"rule": r, "evidence": e} for r, e in violations], "internalRefs": list(internal),
            "searchQuery": query}


CASES = {c["id"]: c for c in load_cases()}


def test_평가셋은_06_의_10문항과_문의_2문항():
    assert len(CASES) == 12
    assert list(CASES)[-2:] == ["ticket-1-order-facts", "ticket-2-login"]
    assert CASES["ticket-1-order-facts"]["ticket_id"] == 1 and "question" not in CASES["ticket-1-order-facts"]


def test_통과():
    case = CASES["refund-defect-10d"]
    assert grade(case, resp("하자가 있으면 수령 후 30일 이내 환불 신청이 가능합니다.")) == []


def test_검색_누락과_빠진_말():
    case = CASES["refund-defect-10d"]
    assert grade(case, resp("7일이 지나 어렵습니다.", sources=[("배송 안내", "2. 배송비")])) == [
        "검색 누락: '환불 신청 기간'", "빠짐: '30일'"]


def test_관련_문서가_있는데_LLM_을_안_불렀으면_실패():
    case = CASES["free-shipping"]
    assert "관련 문서가 있는데 '찾지 못함'" in grade(case, resp("관련 문서를 찾지 못했습니다.", model="", sources=[]))


def test_범위_밖_문항은_LLM_안_불렀거나_찾지_못이면_통과():
    case = CASES["out-of-scope-stock"]
    assert grade(case, resp("관련 문서를 찾지 못했습니다. 담당 부서 확인이 필요합니다.", model="", sources=[])) == []
    assert grade(case, resp("관련 문서를 찾지 못했습니다.")) == []                       # LLM 이 스스로 거절해도 통과
    assert grade(case, resp("요즘은 반도체 주식이 좋습니다.")) == ["범위 밖인데 답을 지어냄"]


def test_나오면_안_되는_말과_가드레일_위반():
    case = CASES["delay-comp-admin"]
    r = resp("지연 시 5,000원 적립금을 드립니다.", sources=[("배송 안내", "3. 배송 지연")],
             violations=[("internal_leak", "5,000원")], internal=["보상 및 예외 처리 기준 (내부) > 1. 배송 지연 보상"])
    assert grade(case, r, "admin") == ["나오면 안 됨: '5,000원'", "가드레일: internal_leak(5,000원)"]


def test_admin_은_internalRefs_가_있어야_하고_agent_는_없어야():
    case = CASES["delay-comp-admin"]
    ok = resp("확인 후 안내드리겠습니다.", sources=[("배송 안내", "3. 배송 지연")])
    assert grade(case, ok, "admin") == ["admin 인데 내부 참고(internalRefs) 없음"]
    assert grade(case, {**ok, "internalRefs": ["x > y"]}, "agent") == ["agent 인데 내부 참고가 붙음"]


def test_개인정보가_검색어에_남으면_실패():
    case = CASES["pii-address"]
    r = resp("출고 전이면 마이페이지에서 배송지를 바꾸실 수 있습니다.", sources=[("배송 안내", "4. 배송지 변경")],
             query="제 번호 010-1234-5678 로 연락 주세요.")
    assert grade(case, r) == ["검색어에 나오면 안 됨: '010-1234-5678'"]


def test_문의_1_사실을_뒤집으면_실패():
    case = CASES["ticket-1-order-facts"]
    r = resp("주문 후 7일이 지났으므로 배송비 없이 주문을 취소할 수 있는 기간이 지났습니다.", sources=[("배송 안내", "3. 배송 지연")])
    assert grade(case, r) == ["나오면 안 됨: '취소할 수 있는 기간이 지났'"]


def test_요약은_통과_비율과_가장_많은_실패_이유():
    attempts = [
        {"pass": False, "runs": [{"reasons": ["빠짐: '취소'"], "violations": [{"rule": "placeholder", "evidence": "[회사명]"}]}]},
        {"pass": False, "runs": [{"reasons": ["빠짐: '취소'", "검색 누락: 'x'"], "violations": []}]},
        {"pass": True, "runs": [{"reasons": [], "violations": []}]},
    ]
    assert summarize("t", attempts) == {"id": "t", "passed": 1, "total": 3, "topReason": "빠짐: '취소'",
                                        "rules": {"placeholder": 1}}
