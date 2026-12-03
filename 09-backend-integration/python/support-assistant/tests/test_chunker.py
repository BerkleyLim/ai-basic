"""step06: 청커가 원본(04-rag/chunker.py)과 글자까지 같은지. 샘플 4개 = 17조각 (원본으로 실측한 값).

실행: python -m pytest tests/test_chunker.py
"""

from app.rag.chunker import Document, chunk_document, load_markdown, parse_markdown, split_long
from app.rag.service import DOCS_DIR


def samples() -> list[Document]:
    return [load_markdown(p) for p in sorted(DOCS_DIR.glob("*.md"))]


def test_샘플_4개는_17조각():
    counts = {d.title: len(chunk_document(d)) for d in samples()}
    assert counts == {"계정 및 보안 안내": 4, "보상 및 예외 처리 기준 (내부)": 3, "환불 및 반품 규정": 5, "배송 안내": 5}
    assert sum(counts.values()) == 17


def test_첫_조각은_머리말_더하기_본문_글자_그대로():
    first = chunk_document(samples()[0])[0]
    assert first.index == 0
    assert first.section == "1. 비밀번호 재설정"
    assert first.content == (
        "[계정 및 보안 안내 > 1. 비밀번호 재설정]\n"
        "로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.\n"
        "상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.\n"
        "고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다.")


def test_front_matter_권한과_출처():
    docs = {d.source_uri: d for d in samples()}
    assert docs["docs/internal_compensation.md"].access_role == "admin"     # 내부 문서
    assert docs["docs/refund_policy.md"].access_role == "agent"
    assert [c.index for c in chunk_document(docs["docs/refund_policy.md"])] == [0, 1, 2, 3, 4]


def test_front_matter_가_없으면_기본값():
    d = parse_markdown("# 제목\n\n## 섹션\n내용", "faq", "upload/faq.md")
    assert (d.title, d.access_role) == ("faq", "agent")
    assert [c.content for c in chunk_document(d)] == ["[faq > 섹션]\n내용"]


def test_빈_섹션과_제목_줄은_버린다():
    d = Document("T", "agent", "x", "# T\n\n## 빈 섹션\n\n## A\n가\n")
    assert [(c.index, c.section) for c in chunk_document(d)] == [(0, "A")]


def test_긴_섹션은_줄_단위로_나누고_끝_50글자를_겹친다():
    lines = [f"{i:02d}" + "가" * 98 for i in range(5)]      # 한 줄 100글자 × 5
    pieces = split_long("\n".join(lines), 300, 50)
    assert len(pieces) == 3
    assert pieces[0] == "\n".join(lines[:2])                  # 2줄 = 201자 (+3번째 줄이면 300 초과)
    # 다음 조각 = 앞 조각(줄바꿈 포함 202자)의 끝 50글자 + 다음 줄들
    tail = ("\n".join(lines[:2]) + "\n")[-50:]
    assert pieces[1] == (tail + "\n".join(lines[2:4])).strip()
    assert pieces[1].startswith("가" * 49 + "\n02")


def test_긴_섹션의_조각마다_같은_머리말():
    body = "## 긴 섹션\n" + "\n".join("나" * 100 for _ in range(5))
    chunks = chunk_document(Document("문서", "agent", "x", body))
    assert len(chunks) == 3
    assert all(c.content.startswith("[문서 > 긴 섹션]\n") for c in chunks)
    assert [c.index for c in chunks] == [0, 1, 2]
