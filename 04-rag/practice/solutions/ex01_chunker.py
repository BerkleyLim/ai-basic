"""[정답] 실습 1: 청커 직접 만들기 (LLM·DB 없이)

정답본: 이 파일
할 일: TODO 를 채워서 Markdown 문서를 '## 섹션' 단위 조각으로 나누고, 조각마다 "[문서 제목 > 섹션]" 머리말을 붙인다.
막히면: ../chunker.py 참고, 정답본: solutions/ex01_chunker.py
실행: python 04-rag/practice/solutions/ex01_chunker.py
"""

from pathlib import Path

DOC = (Path(__file__).resolve().parents[2] / "sample_docs" / "shipping_policy.md").read_text(encoding="utf-8")


def parse_front_matter(text: str) -> tuple[dict, str]:
    """맨 위 --- 사이의 'key: value' 를 dict 로, 나머지를 본문으로."""
    if not text.startswith("---\n"):
        return {}, text
    _, meta_text, body = text.split("---\n", 2)
    meta = {}
    for line in meta_text.splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, body


def split_sections(body: str) -> list[tuple[str, str]]:
    """'## 제목' 줄을 만나면 새 섹션 시작. '# 문서제목' 줄은 버린다. (섹션 제목, 섹션 본문) 목록을 돌려준다."""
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


meta, body = parse_front_matter(DOC)
print("메타데이터:", meta)  # 기대: {'title': '배송 안내', 'access_role': 'agent'}

for i, (section, text) in enumerate(split_sections(body)):
    # TODO 6: 머리말 "[문서 제목 > 섹션 제목]" + 줄바꿈 + 본문 으로 조각 문자열 만들기
    chunk = f"[{meta.get('title', '')} > {section}]\n{text}"
    print(f"\n--- 조각 {i} ({len(chunk)}자) ---\n{chunk}")
# 기대: 조각 5개, 각 조각 첫 줄이 [배송 안내 > 1. 배송 기간] 같은 머리말

# 도전: 섹션 본문이 120자를 넘으면 줄 단위로 다시 나누고, 앞 조각의 끝 30자를 다음 조각 앞에 붙이기 (overlap)
