"""문서 → 조각(청크) 나누기. 04 의 다른 파일들이 가져다 쓴다.

전략 (Markdown 매뉴얼 기준):
1. 제목(## 섹션) 단위로 먼저 자른다 → 의미 단위가 유지된다
2. 섹션이 max_chars 보다 길면 문단(줄) 단위로 다시 나누고, 앞 조각의 끝 일부를 겹친다(overlap) → 문맥이 끊기지 않게
3. 조각마다 "문서 제목 > 섹션 제목" 머리말을 붙인다 → 조각만 떼어 봐도 무슨 내용인지 알 수 있게
   (= contextual chunk header. "3~5일 안에 돌려드립니다" 만 있으면 환불인지 배송인지 모른다)
"""

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Document:
    title: str
    access_role: str
    source_uri: str
    body: str


@dataclass
class Chunk:
    index: int
    section: str
    content: str  # 머리말 포함 (임베딩·LLM 에 넣는 텍스트)


def load_markdown(path: Path) -> Document:
    """--- 로 감싼 머리말(front matter)에서 title, access_role 을 읽는다."""
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        body = m.group(2)
    return Document(
        title=meta.get("title", path.stem),
        access_role=meta.get("access_role", "agent"),
        source_uri=f"sample_docs/{path.name}",
        body=body,
    )


def split_sections(body: str) -> list[tuple[str, str]]:
    """'## 제목' 기준으로 (섹션 제목, 본문) 목록. '# 문서 제목' 줄은 버린다."""
    sections, title, lines = [], "", []
    for line in body.splitlines():
        if line.startswith("## "):
            if lines and "".join(lines).strip():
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
    """긴 본문을 줄 단위로 max_chars 이하로 묶고, 다음 조각 앞에 이전 조각의 끝 overlap 글자를 붙인다."""
    if len(text) <= max_chars:
        return [text]
    pieces, current = [], ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > max_chars:
            pieces.append(current.strip())
            current = current[-overlap:] if overlap else ""
        current += line + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_document(doc: Document, max_chars: int = 300, overlap: int = 50) -> list[Chunk]:
    chunks = []
    for section, text in split_sections(doc.body):
        for piece in split_long(text, max_chars, overlap):
            header = f"[{doc.title} > {section}]"
            chunks.append(Chunk(index=len(chunks), section=section, content=f"{header}\n{piece}"))
    return chunks


def load_all(folder: Path) -> list[Document]:
    return [load_markdown(p) for p in sorted(folder.glob("*.md"))]
