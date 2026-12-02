"""
01. 청킹 — 문서를 검색하기 좋은 조각으로 나누기 (LLM·DB 없이)

배우는 것
- 문서 전체를 통째로 임베딩하면 여러 주제가 섞여 의미가 뭉개진다 → 조각으로 나눈다.
- 제목(섹션) 단위로 자르면 의미 단위가 유지된다. 너무 길면 다시 나누고 조금 겹친다(overlap).
- 조각마다 "문서 > 섹션" 머리말을 붙이면 조각만 봐도 무슨 내용인지 안다 (검색·출처 둘 다 좋아짐).
- 조각 크기를 바꾸면 조각 수가 달라진다 → 크기는 실험으로 정한다.

실행: python 04-rag/01_chunking.py
"""

from pathlib import Path

from chunker import chunk_document, load_all

docs = load_all(Path(__file__).with_name("sample_docs"))

print(f"문서 {len(docs)}개")
for d in docs:
    print(f"- {d.title}  (권한 {d.access_role}, {len(d.body)}자, {d.source_uri})")

# 1. 한 문서를 기본 설정(최대 300자, 겹침 50자)으로
doc = docs[[d.title for d in docs].index("환불 및 반품 규정")]
chunks = chunk_document(doc)
print(f"\n== '{doc.title}' → 조각 {len(chunks)}개 ==")
for c in chunks:
    first_line, _, rest = c.content.partition("\n")
    print(f"[{c.index}] {first_line}  ({len(c.content)}자)")
    print(f"     {rest[:60]}...")

# 2. 크기를 바꾸면? (전체 문서 기준 조각 수)
print("\n== 조각 크기별 조각 수 (전체 문서) ==")
for max_chars in (100, 200, 300, 1000):
    total = sum(len(chunk_document(d, max_chars=max_chars, overlap=30)) for d in docs)
    print(f"max_chars={max_chars:>4} → {total}개")
print("작을수록: 조각이 정확하지만 문맥이 끊김 / 클수록: 문맥은 있지만 여러 주제가 섞여 검색이 흐려짐")
