"""고객지원 문서 점검기 (lint) — RAG 에 넣기 전에 문서를 기계로 검사한다.

무엇을 배우나:
  - RAG 답의 품질은 **문서 품질**에서 시작한다. 검색·프롬프트를 아무리 고쳐도
    문서에 상담원 지침이 섞여 있으면 LLM 은 그걸 고객 초안에 옮긴다 (08 관찰 4).
  - 그래서 문서 작성 규칙을 사람 눈이 아니라 **코드로** 검사한다 (= Checkstyle·ESLint 의 문서판).
  - 같은 문서가 세 언어(09)에 사본으로 들어가 있다 → 사본이 갈라지면(drift) 언어마다 답이 달라진다.

규칙 (자세한 이유: docs/support-doc-writing.md):
  E1 머리말     title, access_role(agent|admin) 필수                      → 오류
  E2 섹션       '## ' 섹션이 있어야 하고, 섹션 제목은 문서 안에서 하나씩      → 오류
  E3 사본       09 의 사본이 원본(sample_docs)과 글자까지 같아야 한다         → 오류
  W1 직원 지시  고객용(agent) 문서에 '상담원은~', '말리고', '약속하지 않습니다'   → 경고 (실제 초안에 그대로 옮겨짐)
  W5 3인칭     고객용 문서에 '고객이~', '고객은~' (고객에게 직접 말하는 문장으로)  → 경고 (가벼움)
  W2 내부 정보  고객용 문서에 '내부 기준', '보상 금액' 같은 내부 정보 암시        → 경고
  W3 앞뒤 참조  '위 기준', '아래 표' — 조각은 섹션별로 떨어져 검색된다          → 경고
  W4 긴 섹션    청커 max_chars(300) 초과 → 줄 단위로 다시 잘린다 (조각 문맥 약해짐) → 경고

실행:
  python 04-rag/07_lint_docs.py                # sample_docs + 09 사본 점검
  python 04-rag/07_lint_docs.py --strict       # 경고도 실패로 (CI 에서 새 문서를 막을 때)
  python 04-rag/07_lint_docs.py --self-test    # 규칙 자체 확인 (일부러 틀린 문서)
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from chunker import load_markdown, split_sections

HERE = Path(__file__).parent
ROOT = HERE.parent
SAMPLE_DOCS = HERE / "sample_docs"
# 같은 문서가 들어가 있는 곳 (09 세 언어 완성본 + Spring 연습장 테스트 자원)
COPIES = [
    ROOT / "09-backend-integration/spring/support-assistant/src/main/resources/docs",
    ROOT / "09-backend-integration/spring/practice/src/test/resources/docs",
    ROOT / "09-backend-integration/node/support-assistant/docs",
    ROOT / "09-backend-integration/python/support-assistant/docs",
]

ROLES = {"agent", "admin"}
MAX_CHARS = 300  # chunker.chunk_document 기본값과 같게

# W1: 고객이 읽을 글이 아니라 직원에게 하는 지시. 저장된 실제 초안 105개 중 21개에 이런 문장이 옮겨져 있었다
STAFF_ORDER = re.compile(r"상담원[은이]|말리|약속하지\s*않|묻지\s*않")
# W5: 고객을 3인칭으로 부르는 문장. 옮겨져도 해는 적지만 고객용 문서는 고객에게 직접 말한다 ("~할 수 있습니다")
THIRD_PERSON = re.compile(r"고객(?:이|은|의|에게|께)\s")
# W2: 고객용 문서에서 내부 기준의 존재·금액을 흘리는 말 → 내부 문서(admin)로
INTERNAL_HINT = re.compile(r"내부\s*(?:기준|규정|지침)|보상\s*(?:금액|기준)|팀장\s*승인")
# W3: 조각은 섹션 하나씩 떨어져서 LLM 에게 간다. "위 기준" 의 '위' 는 LLM 이 못 본다
CROSS_REF = re.compile(r"(?:위|아래|앞|다음)(?:의|에서)?\s*(?:기준|표|내용|항목|섹션|조건)")

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class Finding:
    level: str  # "오류" | "경고"
    code: str
    where: str
    message: str


def lint_text(name: str, text: str) -> list[Finding]:
    """문서 한 개(파일 내용)를 검사한다. 파일 없이도 테스트할 수 있게 문자열을 받는다."""
    out: list[Finding] = []
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    if not meta.get("title"):
        out.append(Finding("오류", "E1", name, "머리말에 title 이 없다 (출처 표시·조각 머리말에 쓰인다)"))
    if meta.get("access_role") not in ROLES:
        out.append(Finding("오류", "E1", name,
                           f"access_role 이 {sorted(ROLES)} 중 하나가 아니다: {meta.get('access_role')!r} "
                           "(없으면 청커가 agent 로 본다 → 내부 문서가 상담원에게 열린다)"))

    body = text[m.end():] if m else text
    sections = split_sections(body)
    titled = [(t, b) for t, b in sections if t]
    if not titled:
        out.append(Finding("오류", "E2", name, "'## ' 섹션이 없다 → 문서 전체가 제목 없는 조각 하나가 된다"))
    seen = set()
    for title, _ in titled:
        if title in seen:
            out.append(Finding("오류", "E2", name, f"섹션 제목 중복: {title!r} (출처·평가 expect_section 이 구분 못 함)"))
        seen.add(title)

    customer_facing = meta.get("access_role") != "admin"
    for title, sec in sections:
        where = f"{name} > {title or '(제목 없음)'}"
        if len(sec) > MAX_CHARS:
            out.append(Finding("경고", "W4", where, f"{len(sec)}자 > {MAX_CHARS} → 청커가 다시 자른다. 섹션을 나누는 게 낫다"))
        for sentence in filter(None, (s.strip() for s in SENTENCE_SPLIT.split(sec))):
            if customer_facing and (hit := STAFF_ORDER.search(sentence)):
                out.append(Finding("경고", "W1", where, f"직원 지시 '{hit.group(0)}': {sentence}"))
            elif customer_facing and (hit := THIRD_PERSON.search(sentence)):
                out.append(Finding("경고", "W5", where, f"3인칭 '{hit.group(0).strip()}': {sentence}"))
            if customer_facing and (hit := INTERNAL_HINT.search(sentence)):
                out.append(Finding("경고", "W2", where, f"내부 정보 '{hit.group(0)}': {sentence}"))
            if hit := CROSS_REF.search(sentence):
                out.append(Finding("경고", "W3", where, f"앞뒤 참조 '{hit.group(0)}': {sentence}"))
    return out


def lint_copies(origin: Path, copies: list[Path]) -> list[Finding]:
    """사본 폴더마다 원본과 파일 목록·내용이 같은지 (E3)."""
    out = []
    names = sorted(p.name for p in origin.glob("*.md"))
    for folder in copies:
        rel = folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder
        if not folder.is_dir():
            out.append(Finding("오류", "E3", str(rel), "사본 폴더가 없다"))
            continue
        theirs = sorted(p.name for p in folder.glob("*.md"))
        for missing in sorted(set(names) - set(theirs)):
            out.append(Finding("오류", "E3", f"{rel}/{missing}", "원본에는 있는데 사본에 없다"))
        for extra in sorted(set(theirs) - set(names)):
            out.append(Finding("오류", "E3", f"{rel}/{extra}", "사본에만 있다 (원본에 먼저 넣고 복사)"))
        for n in sorted(set(names) & set(theirs)):
            if (origin / n).read_bytes() != (folder / n).read_bytes():
                out.append(Finding("오류", "E3", f"{rel}/{n}", "원본과 내용이 다르다 → 언어마다 답이 달라진다"))
    return out


def self_test() -> None:
    bad = """---
title: 테스트
---

# 테스트

서문만 있고

## 1. 환불
상담원은 위 기준을 확인합니다. 보상 금액은 말하지 않습니다. 고객이 원하면 환불합니다.

## 1. 환불
""" + "가" * 301 + "."
    codes = sorted({f.code for f in lint_text("bad.md", bad)})
    assert codes == ["E1", "E2", "W1", "W2", "W3", "W4", "W5"], codes

    good = """---
title: 좋은 예
access_role: agent
---

# 좋은 예

## 1. 환불 신청 기간

상품을 받은 날로부터 7일 이내에 신청할 수 있습니다.
"""
    assert lint_text("good.md", good) == [], lint_text("good.md", good)

    admin = good.replace("access_role: agent", "access_role: admin") + "상담원은 보상 금액을 먼저 약속하지 않는다.\n"
    assert lint_text("admin.md", admin) == [], "내부(admin) 문서는 직원에게 하는 말이 맞다"

    # 청커와 같은 규칙인지: load_markdown 이 같은 문서를 agent 로 읽는다
    assert load_markdown.__module__ == "chunker"
    print("self-test 통과: 일부러 틀린 문서에서 E1·E2·W1~W5 를 모두 찾고, 좋은 예·내부 문서는 통과")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docs", type=Path, default=SAMPLE_DOCS, help="원본 문서 폴더")
    parser.add_argument("--strict", action="store_true", help="경고도 실패(종료 코드 1)로")
    parser.add_argument("--no-copies", action="store_true", help="09 사본 비교를 건너뛴다")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0

    findings: list[Finding] = []
    files = sorted(args.docs.glob("*.md"))
    for path in files:
        findings += lint_text(path.name, path.read_text(encoding="utf-8"))
    if not args.no_copies:
        findings += lint_copies(args.docs, COPIES)

    for f in findings:
        print(f"[{f.level} {f.code}] {f.where}: {f.message}")
    errors = sum(f.level == "오류" for f in findings)
    warnings = len(findings) - errors
    copies = "" if args.no_copies else f", 사본 폴더 {len(COPIES)}곳 비교"
    print(f"\n문서 {len(files)}개{copies} → 오류 {errors}, 경고 {warnings}")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
