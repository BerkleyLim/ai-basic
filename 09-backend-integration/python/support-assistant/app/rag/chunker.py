"""문서 → 조각(청크) 나누기 (step06, Spring 의 MarkdownChunker). 순수 함수 → 단위 테스트 쉬움 (연습장 step06 대상).

원본 알고리즘: 04-rag/chunker.py — 앱이 저장소의 다른 폴더에 의존하지 않게 **import 하지 않고 다시 썼다**.
결과는 글자까지 같다 (샘플 4개 → 17조각, tests/test_chunker.py 가 확인).

전략 (Markdown 매뉴얼 기준):
1. '## ' 섹션 단위로 먼저 자른다 → 의미 단위 유지. '# 문서 제목' 줄은 버린다. 빈 섹션도 버린다.
2. 섹션이 max_chars 보다 길면 줄 단위로 다시 묶고, 앞 조각의 끝 overlap 글자를 다음 조각 앞에 붙인다 → 문맥이 안 끊기게
3. 조각마다 "[문서 제목 > 섹션 제목]" 머리말 → 조각만 떼어 봐도 무슨 내용인지 안다 (contextual chunk header)
"""

import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ACCESS_ROLE = "agent"


@dataclass(frozen=True)
class Document:
    title: str
    access_role: str   # agent / admin (권한 필터는 step07 검색 SQL 에서)
    source_uri: str    # 출처로 보여 줄 값. 같은 값으로 다시 등록하면 교체
    body: str


@dataclass(frozen=True)
class Chunk:
    index: int         # 문서 안에서 0부터
    section: str       # "1. 비밀번호 재설정" (출처를 섹션까지 보여 주려고)
    content: str       # 머리말 포함 본문 = 임베딩·LLM 에 넣는 텍스트


_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_markdown(text: str, default_title: str, source_uri: str) -> Document:
    """'---' 로 감싼 머리말(front matter)에서 title, access_role 을 읽는다. 없으면 default_title / agent."""
    meta: dict[str, str] = {}
    body = text
    m = _FRONT_MATTER.match(text)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        body = m.group(2)
    return Document(
        title=meta.get("title", default_title),
        access_role=meta.get("access_role", DEFAULT_ACCESS_ROLE),
        source_uri=source_uri,
        body=body,
    )


def load_markdown(path: Path) -> Document:
    """앱 안 샘플 문서 (support-assistant/docs/*.md). 제목이 없으면 파일 이름(확장자 뺀)."""
    return parse_markdown(path.read_text(encoding="utf-8"), path.stem, f"docs/{path.name}")


def split_sections(body: str) -> list[tuple[str, str]]:
    """'## 제목' 기준으로 (섹션 제목, 본문) 목록. '# 문서 제목' 줄은 버리고, 내용 없는 섹션도 버린다."""
    sections: list[tuple[str, str]] = []
    title, lines = "", []
    for line in body.splitlines():
        if line.startswith("## "):
            if "".join(lines).strip():
                sections.append((title, "\n".join(lines).strip()))
            title, lines = line[3:].strip(), []
        elif line.startswith("# "):
            continue
        else:
            lines.append(line)
    if "".join(lines).strip():
        sections.append((title, "\n".join(lines).strip()))
    return sections


def split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    """긴 본문을 줄 단위로 max_chars 이하로 묶고, 다음 조각 앞에 이전 조각의 끝 overlap 글자를 붙인다.
    (한 줄이 max_chars 보다 길면 그 줄은 자르지 않는다 → 그 조각만 max_chars 를 넘는다. 원본과 같은 동작)"""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > max_chars:
            pieces.append(current.strip())
            current = current[-overlap:] if overlap else ""   # 글자(코드 포인트) 단위
        current += line + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_document(doc: Document, max_chars: int = 300, overlap: int = 50) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, text in split_sections(doc.body):
        header = f"[{doc.title} > {section}]"
        for piece in split_long(text, max_chars, overlap):
            chunks.append(Chunk(index=len(chunks), section=section, content=f"{header}\n{piece}"))
    return chunks
