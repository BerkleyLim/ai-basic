"""실습 1: 청커 직접 만들기 (LLM·DB 없이)

할 일: TODO 를 채워서 Markdown 문서를 '## 섹션' 단위 조각으로 나누고, 조각마다 "[문서 제목 > 섹션]" 머리말을 붙인다.
막히면: ../chunker.py 참고, 정답본: solutions/ex01_chunker.py
실행: python 04-rag/practice/ex01_chunker.py
"""

from pathlib import Path

DOC = (Path(__file__).resolve().parents[1] / "sample_docs" / "shipping_policy.md").read_text(encoding="utf-8")


def parse_front_matter(text: str) -> tuple[dict, str]:
    """맨 위 --- 사이의 'key: value' 를 dict 로, 나머지를 본문으로."""
    # TODO 1: text 가 "---\n" 으로 시작하면, 두 번째 "---\n" 까지를 메타데이터로 읽는다
    #   힌트: text.split("---\n", 2) → ["", "title: ...\naccess_role: ...\n", "본문"]
    return {}, text


def split_sections(body: str) -> list[tuple[str, str]]:
    """'## 제목' 줄을 만나면 새 섹션 시작. '# 문서제목' 줄은 버린다. (섹션 제목, 섹션 본문) 목록을 돌려준다."""
    sections: list[tuple[str, str]] = []
    title, lines = "", []
    for line in body.splitlines():
        # TODO 2: line 이 "## " 로 시작하면 → 지금까지 모은 lines 를 (title, 본문) 으로 sections 에 넣고 새 title 시작
        # TODO 3: line 이 "# " 로 시작하면 → 건너뛴다
        # TODO 4: 그 외 → lines 에 추가
        pass
    # TODO 5: 마지막 섹션도 넣기
    return sections


meta, body = parse_front_matter(DOC)
print("메타데이터:", meta)  # 기대: {'title': '배송 안내', 'access_role': 'agent'}

for i, (section, text) in enumerate(split_sections(body)):
    # TODO 6: 머리말 "[문서 제목 > 섹션 제목]" + 줄바꿈 + 본문 으로 조각 문자열 만들기
    chunk = text
    print(f"\n--- 조각 {i} ({len(chunk)}자) ---\n{chunk}")
# 기대: 조각 5개, 각 조각 첫 줄이 [배송 안내 > 1. 배송 기간] 같은 머리말

# 도전: 섹션 본문이 120자를 넘으면 줄 단위로 다시 나누고, 앞 조각의 끝 30자를 다음 조각 앞에 붙이기 (overlap)
