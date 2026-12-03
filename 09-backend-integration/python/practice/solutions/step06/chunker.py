"""[정답] Step06 실습: 문서 → 조각(청크) 나누기 — RAG 의 "넣기" 첫 단계

배경: 임베딩 모델은 긴 글을 한 벡터로 뭉개 버린다. 그래서 문서를 '## 섹션' 단위(의미 단위)로 자르고,
      조각마다 "[문서 제목 > 섹션 제목]" 머리말을 붙인다 → "3~5일 안에 돌려드립니다" 만 떼어 봐도 환불인지 배송인지 안다.
규칙: 04-rag/chunker.py 와 결과가 글자까지 같아야 한다 (샘플 4개 → 17조각).

할 일: TODO 를 채워서 tests/test_step06_chunker.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step06_chunker.py
완성본: python/support-assistant/app/rag/chunker.py
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    title: str
    access_role: str
    source_uri: str
    body: str


@dataclass(frozen=True)
class Chunk:
    index: int
    section: str
    content: str


_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_markdown(text: str, default_title: str, source_uri: str) -> Document:
    meta: dict[str, str] = {}
    body = text
    m = _FRONT_MATTER.match(text)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        body = m.group(2)
    return Document(meta.get("title", default_title), meta.get("access_role", "agent"), source_uri, body)


def split_sections(body: str) -> list[tuple[str, str]]:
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
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > max_chars:
            pieces.append(current.strip())
            current = current[-overlap:] if overlap else ""
        current += line + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_document(doc: Document, max_chars: int = 300, overlap: int = 50) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, text in split_sections(doc.body):
        for piece in split_long(text, max_chars, overlap):
            chunks.append(Chunk(len(chunks), section, f"[{doc.title} > {section}]\n{piece}"))
    return chunks
