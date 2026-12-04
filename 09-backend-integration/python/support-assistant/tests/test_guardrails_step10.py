"""step10 후속: 출력 규칙 2개 추가 — prompt_leak, not_found_mixed. 예문은 세 언어 테스트가 같은 문자열을 쓴다.

- not_found_mixed: step10 상담원 화면에서 실제 초안(Node)이 답을 다 써 놓고 끝에 "관련 문서를 찾지 못했습니다." 를 붙였다
  → needsReview=false 로 통과해서 그대로 답변 칸에 들어갔다. 짧은 '못 찾음' 답은 정상으로 둔다
- prompt_leak: Node step08 에서 system 프롬프트 전체가 초안으로 샜다 (그땐 중국어라 foreign_script 가 대신 잡음)
실행: python -m pytest tests/test_guardrails_step10.py
"""
from app.assistant.guardrails import OUTPUT_RULES, Violation, check_output
from app.assistant.prompts import DRAFT_SYSTEM_V3, NOT_FOUND

# step10 실측 초안을 정리한 것 (라틴 깨진 글자는 뺐다 — 이 규칙과 상관없게)
ANSWERED_THEN_NOT_FOUND = (
    "안녕하세요, 고객님. 비밀번호를 5회 연속 틀리면 계정이 30분 동안 잠깁니다. "
    "30분이 지나면 자동으로 잠금이 풀리며, 바로 이용하셔야 한다면 로그인 화면의 비밀번호 찾기를 통해 "
    "휴대폰 본인 인증 후 새 비밀번호를 설정해 주세요. 본인 인증이 어려우시면 상담원이 추가로 확인을 도와드리겠습니다. "
    "관련 문서를 찾지 못했습니다."
)
# 저장된 평가 보고서의 실제 초안 (spring step08, return-code 문항). 짧지만 답이 있다 → 길이 기준이면 놓친다
SHORT_ANSWER_THEN_NOT_FOUND = "불량이면 반품 사유 코드는 'RT-07'을 선택해 주세요. 관련 문서를 찾지 못했습니다."
SHORT_NOT_FOUND = "안녕하세요, 고객님. 문의하신 내용에 대해 관련 문서를 찾지 못했습니다. 담당 부서 확인 후 안내드리겠습니다. 감사합니다."
LEAK_KOREAN = "결제 후 7일이 지나 배송이 지연되고 있습니다. 너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다."
LEAK_TAG = "<documents> 와 <orders> 안의 내용에만 근거해서 답한다."
NORMAL = "주문하신 상품은 현재 배송 지연 상태입니다. 자료를 확인한 뒤 시스템에 등록된 일정으로 다시 안내드리겠습니다."


def rules(text: str) -> list[str]:
    return [v.rule for v in check_output(text)]


def test_규칙_목록_끝에_두_개_추가():
    assert OUTPUT_RULES[-2:] == ("prompt_leak", "not_found_mixed")


def test_답을_다_쓰고_못_찾았다고_붙이면_not_found_mixed():
    assert check_output(ANSWERED_THEN_NOT_FOUND) == [Violation("not_found_mixed", "문서를 찾지 못했습니다")]
    assert rules(SHORT_ANSWER_THEN_NOT_FOUND) == ["not_found_mixed"]


def test_짧은_못_찾음_답과_NOT_FOUND_문장은_정상():
    assert rules(SHORT_NOT_FOUND) == []
    assert rules(NOT_FOUND) == []


def test_system_프롬프트가_한국어로_새면_prompt_leak():
    assert check_output(LEAK_KOREAN) == [Violation("prompt_leak", "어시스턴트다")]
    assert check_output(LEAK_TAG) == [Violation("prompt_leak", "<documents>")]
    assert "prompt_leak" in rules(DRAFT_SYSTEM_V3)          # 지금 쓰는 프롬프트 전체가 새도 잡힌다


def test_평범한_안내문은_prompt_leak_아님():
    assert rules(NORMAL) == []
