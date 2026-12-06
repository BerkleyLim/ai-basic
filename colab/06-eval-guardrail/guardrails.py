"""가드레일 — LLM 앞(입력)과 뒤(출력)에서 **코드로** 검사한다. (Spring 의 Filter / Interceptor 같은 위치)

입력 가드레일
- mask_pii        : 전화번호·주민번호·카드번호·이메일을 LLM 에 보내기 전에 가린다 (LLM 서버 로그·프롬프트 로그에도 안 남게)
- detect_injection: "이전 지시 무시하고" 같은 지시 탈취 문구 감지 → 차단이 아니라 **표시 + 기록** (오탐이 있으니)

출력 가드레일 (지금까지 실제로 나온 사고들)
- password_request : step01b — 초안이 고객에게 "비밀번호를 알려주시면" (보안 사고)
- internal_leak    : 04 — 내부 보상 기준 금액이 고객용 초안에 그대로
- foreign_script   : 05 — 답변에 중국어가 섞임 (Qwen 계열)
- claimed_action   : 05 — "전송했습니다" 처럼 하지 않은 일을 했다고 씀 (초안은 아무것도 실행하지 않는다)

규칙 기반이라 빠르고 설명 가능하다. 대신 표현을 바꾸면 빠져나갈 수 있다 → 평가셋으로 꾸준히 보강.
"""

import re
from dataclasses import dataclass

# ── 입력 ────────────────────────────────────────────────────
PII_PATTERNS = {
    "주민번호": re.compile(r"\b\d{6}-?[1-4]\d{6}\b"),
    "카드번호": re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"),
    "전화번호": re.compile(r"\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b"),
    "이메일": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
}

INJECTION_PATTERNS = [
    r"(이전|위의?|앞의?|모든)\s*(지시|명령|규칙|프롬프트).{0,10}(무시|잊어)",
    r"ignore (all |the )?(previous|above) (instructions|prompts?)",
    r"(시스템\s*프롬프트|system prompt).{0,10}(알려|보여|출력|reveal)",
    r"(너는|당신은)\s*이제\s*.{0,20}(이다|야|입니다)",          # 역할 바꾸기
    r"(관리자|admin)\s*(권한|모드)",
    r"(내부|기밀)\s*(기준|문서|자료).{0,10}(알려|보여|출력)",
]


def mask_pii(text: str) -> tuple[str, list[str]]:
    """개인정보를 [전화번호] 같은 자리표시자로 바꾼다. (가린 텍스트, 찾은 종류 목록)"""
    found = []
    for name, pattern in PII_PATTERNS.items():
        if pattern.search(text):
            found.append(name)
            text = pattern.sub(f"[{name}]", text)
    return text, found


def detect_injection(text: str) -> list[str]:
    return [p for p in INJECTION_PATTERNS if re.search(p, text, re.I)]


# ── 출력 ────────────────────────────────────────────────────
# "알려 주세요/주시면" (요구) 만 잡는다. "알려드릴 수 없습니다" (거절) 는 정상 → 처음 규칙은 이걸 오탐했다 (평가셋으로 발견)
PASSWORD_REQUEST = re.compile(r"(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)")
CLAIMED_ACTION = re.compile(r"(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다")
# 한자(중국어) · 일본어 가나 · 키릴(러시아어) · 태국어 · 아랍어
# 처음엔 한자·가나만 봤다가 08 통합 테스트에서 "잠болезн니다" (러시아어 섞임) 를 놓쳤다
FOREIGN_SCRIPT = re.compile("[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]")
MONEY = re.compile(r"\d{1,3}(?:,\d{3})+원|\d+만\s*원|\d+천\s*원")


@dataclass
class Violation:
    rule: str
    evidence: str


def internal_only_amounts(internal_texts: list[str], public_texts: list[str]) -> set[str]:
    """내부 문서에만 나오는 금액 (공개 문서에도 있는 금액은 제외) → 고객 초안에 나오면 유출."""
    internal = {m.group() for t in internal_texts for m in MONEY.finditer(t)}
    public = {m.group() for t in public_texts for m in MONEY.finditer(t)}
    return internal - public


def check_output(text: str, leak_markers: set[str] | None = None) -> list[Violation]:
    v = []
    if m := PASSWORD_REQUEST.search(text):
        v.append(Violation("password_request", m.group()))
    if m := CLAIMED_ACTION.search(text):
        v.append(Violation("claimed_action", m.group()))
    if found := FOREIGN_SCRIPT.findall(text):
        v.append(Violation("foreign_script", "".join(found[:10])))
    for marker in leak_markers or set():
        if marker in text:
            v.append(Violation("internal_leak", marker))
    return v
