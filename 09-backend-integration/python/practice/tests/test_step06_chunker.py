"""Step06 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
샘플 문서는 완성본 폴더의 것을 읽는다 (python/support-assistant/docs, 04-rag/sample_docs 의 복사본)."""

from pathlib import Path

from step06.chunker import Document, chunk_document, parse_markdown, split_long, split_sections

DOCS = Path(__file__).resolve().parents[2] / "support-assistant" / "docs"


def load(name: str) -> Document:
    return parse_markdown((DOCS / name).read_text(encoding="utf-8"), Path(name).stem, f"docs/{name}")


def test_front_matter_에서_제목과_권한을_읽는다():
    d = load("internal_compensation.md")
    assert d.title == "보상 및 예외 처리 기준 (내부)"
    assert d.access_role == "admin"
    assert not d.body.startswith("---")
    d = parse_markdown("# 제목\n## 섹션\n내용", "faq", "upload/faq.md")    # 머리말 없음
    assert (d.title, d.access_role, d.body) == ("faq", "agent", "# 제목\n## 섹션\n내용")


def test_섹션으로_자르고_제목_줄과_빈_섹션은_버린다():
    assert split_sections("# 문서\n\n## A\n가\n나\n\n## 빈 섹션\n\n## B\n다\n") == [("A", "가\n나"), ("B", "다")]


def test_샘플_4개는_17조각():
    counts = [len(chunk_document(load(p.name))) for p in sorted(DOCS.glob("*.md"))]
    assert counts == [4, 3, 5, 5]     # account_security, internal_compensation, refund_policy, shipping_policy


def test_첫_조각은_머리말_더하기_본문_글자_그대로():
    first = chunk_document(load("account_security.md"))[0]
    assert (first.index, first.section) == (0, "1. 비밀번호 재설정")
    assert first.content == (
        "[계정 및 보안 안내 > 1. 비밀번호 재설정]\n"
        "로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.\n"
        "상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.\n"
        "고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다.")


def test_짧은_본문은_그대로_한_조각():
    assert split_long("가\n나", 300, 50) == ["가\n나"]


def test_긴_본문은_줄_단위로_나누고_끝_50글자를_겹친다():
    lines = [f"{i:02d}" + "가" * 98 for i in range(5)]      # 한 줄 100글자 × 5
    pieces = split_long("\n".join(lines), 300, 50)
    assert len(pieces) == 3
    assert pieces[0] == "\n".join(lines[:2])
    assert pieces[1] == "가" * 49 + "\n" + "\n".join(lines[2:4])   # 앞 조각 끝 50글자 = "가"×49 + 줄바꿈
    assert pieces[2].endswith(lines[4])


def test_긴_섹션은_조각마다_같은_머리말과_이어지는_index():
    body = "## 긴 섹션\n" + "\n".join("나" * 100 for _ in range(5)) + "\n## 짧은 섹션\n끝"
    chunks = chunk_document(Document("문서", "agent", "x", body))
    assert [c.index for c in chunks] == [0, 1, 2, 3]
    assert all(c.content.startswith("[문서 > 긴 섹션]\n") for c in chunks[:3])
    assert chunks[3].content == "[문서 > 짧은 섹션]\n끝"
