"""[정답] Step08 실습: 출력 가드레일 check_output — LLM 이 쓴 초안을 **코드로** 검사한다 (6규칙)

배경: 7B 모델 초안에서 실제로 나온 사고들. 프롬프트로 "하지 마" 라고 해도 또 나온다 → 코드로 잡아서 표시한다.
      잡아도 **막거나 고치지 않는다**. 위반 목록을 돌려주면 앱이 needsReview=True 로 상담원에게 넘긴다.
규칙 (이 순서대로 결과 목록에 넣는다):
  1. password_request : PASSWORD_REQUEST 가 처음 걸린 글자            ("비밀번호를 알려주시면")
  2. claimed_action   : CLAIMED_ACTION 이 처음 걸린 글자              ("전송하였습니다")
  3. foreign_script   : FOREIGN_SCRIPT 에 걸린 글자 전부 중 앞 10개를 이어 붙인 것 ("客户的订单")
  4. internal_leak    : leak_markers 중 초안에 있는 것마다 하나씩 — **정렬한 순서로** (set 순서는 실행마다 다를 수 있다)
  5. invented_contact : CONTACT_PATTERNS 로 찾은 연락처(패턴 순서 → 나온 순서, 중복 제거) 중 allowed_contacts 에 없는 것마다 하나씩
  6. placeholder      : PLACEHOLDER 로 찾은 [...] (나온 순서, 중복 제거) 중 MASK_TAGS 가 아닌 것마다 하나씩

실행 (practice 폴더에서):  PRACTICE_SOLUTIONS=1 python -m pytest tests/test_step08_output_guard.py
완성본: python/support-assistant/app/assistant/guardrails.py 의 check_output
"""

import re
from dataclasses import dataclass

PASSWORD_REQUEST = re.compile(r"(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)")
CLAIMED_ACTION = re.compile(r"(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다")
FOREIGN_SCRIPT = re.compile("[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]")   # 한자 · 가나 · 키릴 · 태국 · 아랍
CONTACT_PATTERNS = [
    re.compile(r"0\d{1,2}[- ]?\d{3,4}[- ]?\d{4}"),   # 전화번호
    re.compile(r"0\d{1,2}-X{3,4}-X{4}"),             # X 로 가린 번호 "010-XXXX-XXXX"
    re.compile(r"https?://\S+"),                      # 링크
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),       # 이메일
]
PLACEHOLDER = re.compile(r"\[[^\]\n]{1,30}\]")
MASK_TAGS = {"[주민번호]", "[카드번호]", "[전화번호]", "[이메일]"}   # 입력 마스킹이 넣은 태그 → 자리표시자 아님


@dataclass(frozen=True)
class Violation:
    rule: str
    evidence: str


def find_contacts(text: str) -> list[str]:
    """연락처 꼴 문자열 (패턴 순서 → 나온 순서, 중복 제거). allowed_contacts 를 만들 때도 쓴다."""
    found = [m.group() for p in CONTACT_PATTERNS for m in p.finditer(text)]
    return list(dict.fromkeys(found))


def check_output(text: str, leak_markers: set[str] | None = None,
                 allowed_contacts: set[str] | None = None) -> list[Violation]:
    v: list[Violation] = []
    if m := PASSWORD_REQUEST.search(text):
        v.append(Violation("password_request", m.group()))
    if m := CLAIMED_ACTION.search(text):
        v.append(Violation("claimed_action", m.group()))
    if found := FOREIGN_SCRIPT.findall(text):
        v.append(Violation("foreign_script", "".join(found[:10])))
    for marker in sorted(leak_markers or set()):
        if marker in text:
            v.append(Violation("internal_leak", marker))
    allowed = allowed_contacts or set()
    for contact in find_contacts(text):
        if contact not in allowed:
            v.append(Violation("invented_contact", contact))
    for tag in dict.fromkeys(m.group() for m in PLACEHOLDER.finditer(text)):
        if tag not in MASK_TAGS:
            v.append(Violation("placeholder", tag))
    return v
