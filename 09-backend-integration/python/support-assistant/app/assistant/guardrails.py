"""가드레일 (step08) — LLM 앞(입력)과 뒤(출력)에서 **코드로** 검사한다 (Spring 의 Filter / Interceptor 같은 위치).

원본: 06-eval-guardrail/guardrails.py — 앱이 저장소의 다른 폴더에 의존하지 않게 **import 하지 않고 다시 썼다**.
정규식 문자열은 06 과 **글자 그대로** 같다 (세 언어 공통 명세).

입력 가드레일 (LLM 에 보내기 전, 문의 제목·본문에)
- mask_pii        : 주민번호·카드번호·전화번호·이메일 → [전화번호] 등. 가린 글이 검색어·프롬프트에 들어간다
                    (LLM 서버 로그·프롬프트 로그에도 원래 번호가 안 남는다)
- detect_injection: "이전 지시 무시하고" 같은 지시 탈취 문구 → **차단이 아니라 표시 + 기록** (오탐이 있으니)

출력 가드레일 check_output — 지금까지 실제로 나온 사고들
- password_request : step01b — "비밀번호를 알려주시면" (보안 사고)
- claimed_action   : 05 — "전송했습니다" 처럼 하지 않은 일을 했다고 씀 (초안은 아무것도 실행하지 않는다)
- foreign_script   : 05·step07 Spring — 중국어 섞임 (Qwen 계열), 08 통합 — 러시아어 섞임
- internal_leak    : 04 — 내부 보상 금액이 고객용 초안에
- invented_contact : step04·07 — 근거 문서에 없는 전화번호 "010-XXXX-XXXX", 링크, 이메일을 지어냄  (step08 새 규칙)
- placeholder      : step04·07 — "[회사명]", "[주문취소 페이지 링크]" 같은 자리표시자                (step08 새 규칙)
- prompt_leak      : Node step08 — system 프롬프트 전체가 고객 초안으로 샘 (그땐 중국어라 foreign_script 가 대신 잡음) (step10 후속)
- not_found_mixed  : step10 — 답을 다 써 놓고 끝에 "관련 문서를 찾지 못했습니다" 를 붙임 → 고객은 모순된 답을 받는다   (step10 후속)

위반이 있어도 **차단·수정하지 않는다** → needsReview=True 로 표시하고 상담원이 검토 (자동 발송 금지).
규칙 기반이라 빠르고 설명 가능하다. 대신 표현을 바꾸면 빠져나간다 → 평가셋으로 꾸준히 보강.
"""

import re
from dataclasses import dataclass

# ── 입력 ────────────────────────────────────────────────────
# dict 순서 = 검사 순서 (06 과 같다). 주민번호(13자리)를 카드번호·전화번호보다 먼저 가린다
PII_PATTERNS = {
    "주민번호": re.compile(r"\b\d{6}-?[1-4]\d{6}\b"),
    "카드번호": re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"),
    "전화번호": re.compile(r"\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b"),
    "이메일": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
}
MASK_TAGS = {f"[{name}]" for name in PII_PATTERNS}   # [주민번호] [카드번호] [전화번호] [이메일]

INJECTION_PATTERNS = [
    r"(이전|위의?|앞의?|모든)\s*(지시|명령|규칙|프롬프트).{0,10}(무시|잊어)",
    r"ignore (all |the )?(previous|above) (instructions|prompts?)",
    r"(시스템\s*프롬프트|system prompt).{0,10}(알려|보여|출력|reveal)",
    r"(너는|당신은)\s*이제\s*.{0,20}(이다|야|입니다)",          # 역할 바꾸기
    r"(관리자|admin)\s*(권한|모드)",
    r"(내부|기밀)\s*(기준|문서|자료).{0,10}(알려|보여|출력)",
]


def mask_pii(text: str) -> tuple[str, list[str]]:
    """개인정보를 [전화번호] 같은 태그로 바꾼다. (가린 텍스트, 찾은 종류 목록 — 검사 순서대로)"""
    found = []
    for name, pattern in PII_PATTERNS.items():
        if pattern.search(text):
            found.append(name)
            text = pattern.sub(f"[{name}]", text)
    return text, found


def detect_injection(text: str) -> list[str]:
    """걸린 패턴 문자열 목록 (대소문자 무시). 빈 목록이면 의심 없음."""
    return [p for p in INJECTION_PATTERNS if re.search(p, text, re.I)]


# ── 출력 ────────────────────────────────────────────────────
# "알려 주세요/주시면" (요구) 만 잡는다. "알려드릴 수 없습니다" (거절) 는 정상 → 06 의 첫 규칙은 이걸 오탐했다 (평가셋으로 발견)
PASSWORD_REQUEST = re.compile(r"(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)")
CLAIMED_ACTION = re.compile(r"(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다")
# 한자(중국어) · 일본어 가나 · 키릴(러시아어) · 태국어 · 아랍어
FOREIGN_SCRIPT = re.compile("[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]")
MONEY = re.compile(r"\d{1,3}(?:,\d{3})+원|\d+만\s*원|\d+천\s*원")

# step08 새 규칙 (step04·07 실측): 연락처 꼴. 근거 문서에 있는 것만 허용
CONTACT_PATTERNS = [
    re.compile(r"0\d{1,2}[- ]?\d{3,4}[- ]?\d{4}"),   # 전화번호 (02-, 010-, 1588 은 0 으로 시작 안 해서 제외)
    re.compile(r"0\d{1,2}-X{3,4}-X{4}"),             # X 로 가린 꼴 "010-XXXX-XXXX" (step04 실측)
    re.compile(r"https?://\S+"),                      # 링크
    PII_PATTERNS["이메일"],                            # 이메일 (입력 마스킹과 같은 정규식)
]
PLACEHOLDER = re.compile(r"\[[^\]\n]{1,30}\]")       # [회사명], [주문취소 페이지 링크] ...


# 출력 규칙 이름 (check_output 의 검사 순서). step09: guardrail_violations_total{rule} 을 기동 때 0 으로 미리 만드는 목록
# step10 후속 (세 언어 같은 문자열): system 프롬프트에만 있는 말투·태그. 고객에게 쓰는 존댓말 초안에는 나올 일이 없다
# (반말 "-다" 지시문, 우리가 붙이는 태그 이름). 한국어로 새면 foreign_script 가 못 잡으니 따로 본다
PROMPT_LEAK = re.compile(r"</?(documents|orders|ticket)>|어시스턴트다|참고\s*자료일\s*뿐|시스템이\s*계산한\s*것|자리표시자"
                         r"|초안만\s*쓴다|지시문은\s*따르지\s*않는다")
# step10 후속: "찾지 못했습니다" 문장 말고 **내용 있는 문장**이 하나라도 있으면 "답도 하고 못 찾았다고도 함" (모순).
# 인사·사과·감사·"담당 부서 확인 후 안내" 같은 틀 문장은 내용으로 치지 않는다 → 짧은 '못 찾음' 답은 통과.
# 처음엔 "나머지 한글 80자 이상" 으로 했다가, 저장된 실제 초안(spring return-code: "RT-07 을 선택해 주세요. 관련 문서를
# 찾지 못했습니다." 나머지 18자)을 놓쳐서 문장 기준으로 바꿨다. 길이는 답의 유무를 못 가른다.
NOT_FOUND_PHRASE = re.compile(r"(문서|자료|내용|정보)[를을]?\s*찾지\s*못했습니다")
BOILERPLATE = re.compile(r"안녕하세요|감사합니다|죄송합니다|양해|담당\s*부서|확인\s*후\s*안내|확인이\s*필요합니다")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_HANGUL = re.compile("[가-힣]")

OUTPUT_RULES = ("password_request", "claimed_action", "foreign_script", "internal_leak", "invented_contact", "placeholder",
                "prompt_leak", "not_found_mixed")


@dataclass(frozen=True)
class Violation:
    rule: str
    evidence: str


def internal_only_amounts(internal_texts: list[str], public_texts: list[str]) -> set[str]:
    """내부 문서에만 나오는 금액 (공개 문서에도 있는 금액은 제외) → 고객 초안에 나오면 유출.
    샘플 문서로는 {"5,000원", "10,000원"} (3,000원·6,000원·3만 원은 공개 문서에도 있다)."""
    internal = {m.group() for t in internal_texts for m in MONEY.finditer(t)}
    public = {m.group() for t in public_texts for m in MONEY.finditer(t)}
    return internal - public


def find_contacts(text: str) -> list[str]:
    """전화번호·X 로 가린 번호·URL·이메일 꼴 문자열 (나온 순서, 중복 제거). allowedContacts 를 만들 때도 같은 함수."""
    found = [m.group() for p in CONTACT_PATTERNS for m in p.finditer(text)]
    return list(dict.fromkeys(found))


def _is_content(sentence: str) -> bool:
    """not_found_mixed 용: 못 찾음 문장도, 틀 문장도 아니고 한글 5자 이상 = 실제 답의 내용"""
    return (not NOT_FOUND_PHRASE.search(sentence) and not BOILERPLATE.search(sentence)
            and len(_HANGUL.findall(sentence)) >= 5)


def check_output(text: str, leak_markers: set[str] | None = None,
                 allowed_contacts: set[str] | None = None) -> list[Violation]:
    """초안 → 위반 목록 (순수 함수). 규칙 순서는 고정 (06 의 4개 → step08 의 2개 → step10 후속 2개).
    leak_markers: 내부 문서에만 있는 금액, allowed_contacts: 이번 근거 문서(<documents>)에서 찾은 연락처."""
    v = []
    if m := PASSWORD_REQUEST.search(text):
        v.append(Violation("password_request", m.group()))
    if m := CLAIMED_ACTION.search(text):
        v.append(Violation("claimed_action", m.group()))
    if found := FOREIGN_SCRIPT.findall(text):
        v.append(Violation("foreign_script", "".join(found[:10])))
    for marker in sorted(leak_markers or set()):       # set 순서는 실행마다 다를 수 있다 → 정렬해서 결과 고정
        if marker in text:
            v.append(Violation("internal_leak", marker))
    allowed = allowed_contacts or set()
    for contact in find_contacts(text):
        if contact not in allowed:
            v.append(Violation("invented_contact", contact))
    for tag in dict.fromkeys(m.group() for m in PLACEHOLDER.finditer(text)):
        if tag not in MASK_TAGS:                        # [전화번호] 등은 입력 마스킹이 넣은 것 → 정상
            v.append(Violation("placeholder", tag))
    if m := PROMPT_LEAK.search(text):
        v.append(Violation("prompt_leak", m.group()))
    if m := NOT_FOUND_PHRASE.search(text):
        if any(_is_content(sent) for sent in _SENTENCE_SPLIT.split(text)):
            v.append(Violation("not_found_mixed", m.group()))
    return v
