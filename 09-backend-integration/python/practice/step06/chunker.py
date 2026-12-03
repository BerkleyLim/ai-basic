"""Step06 실습: 문서 → 조각(청크) 나누기 — RAG 의 "넣기" 첫 단계

배경: 임베딩 모델은 긴 글을 한 벡터로 뭉개 버린다. 그래서 문서를 '## 섹션' 단위(의미 단위)로 자르고,
      조각마다 "[문서 제목 > 섹션 제목]" 머리말을 붙인다 → "3~5일 안에 돌려드립니다" 만 떼어 봐도 환불인지 배송인지 안다.
규칙: 04-rag/chunker.py 와 결과가 글자까지 같아야 한다 (샘플 4개 → 17조각).

할 일: TODO 를 채워서 tests/test_step06_chunker.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step06_chunker.py
막히면: solutions/step06/chunker.py
완성본: python/support-assistant/app/rag/chunker.py
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    title: str
    access_role: str   # agent / admin
    source_uri: str
    body: str


@dataclass(frozen=True)
class Chunk:
    index: int         # 문서 안에서 0부터
    section: str       # "1. 비밀번호 재설정"
    content: str       # "[문서 제목 > 섹션 제목]\n" + 본문


# 머리말(front matter):  ---\ntitle: ...\naccess_role: ...\n---\n본문
_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_markdown(text: str, default_title: str, source_uri: str) -> Document:
    # TODO 1: _FRONT_MATTER.match(text) 가 맞으면 group(1) 의 줄마다 "키: 값" 을 읽고 (힌트: line.partition(":")),
    #         body = group(2). 안 맞으면 body = text 그대로.
    #         title 이 없으면 default_title, access_role 이 없으면 "agent"
    raise NotImplementedError("TODO 1")


def split_sections(body: str) -> list[tuple[str, str]]:
    # TODO 2: 줄마다
    #   "## " 로 시작 → 지금까지 모은 줄이 비어 있지 않으면 (섹션 제목, "\n".join(줄).strip()) 추가, 새 섹션 시작 (제목 = line[3:].strip())
    #   "# "  로 시작 → 버린다 (문서 제목 줄)
    #   그 밖        → 모은다
    #   끝나면 마지막 섹션도 (비어 있지 않으면) 추가
    raise NotImplementedError("TODO 2")


def split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    # TODO 3: len(text) <= max_chars 면 [text]
    #   아니면 current = "" 에 줄을 (line + "\n") 붙여 가다가, current 가 있고 len(current) + len(line) + 1 > max_chars 면
    #     current.strip() 을 조각으로 내보내고, current = current[-overlap:] (overlap 이 0 이면 "") 에서 다시 시작
    #   끝나고 current.strip() 이 남아 있으면 마지막 조각
    raise NotImplementedError("TODO 3")


def chunk_document(doc: Document, max_chars: int = 300, overlap: int = 50) -> list[Chunk]:
    # TODO 4: 섹션마다 split_long → 조각마다 Chunk(index=지금까지 조각 수, section, f"[{doc.title} > {section}]\n{조각}")
    raise NotImplementedError("TODO 4")
