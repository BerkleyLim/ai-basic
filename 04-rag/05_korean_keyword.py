"""
05. 한국어 키워드 검색 — 추가 설치 없이 어디까지 되나 (폐쇄망 기준)

배우는 것
- PostgreSQL 'simple' 은 띄어쓰기로만 자른다 → "환불은" ≠ "환불". 문장 질문은 키워드 검색이 0건이 되기 쉽다.
- 형태소 분석기(mecab-ko, nori)·pg_bigm 은 설치·반입이 필요하다. 그 전에 **설치 없이** 되는 방법을 같은 질문으로 비교한다.
    A simple       지금 방식 (띄어쓰기 단위, OR)
    B 조사+접두어   질문 단어 끝의 조사를 떼고 접두어 검색 '환불:*' ("환불은"·"환불이" 다 맞음). **스키마 변경 없음**
    C 2글자 조각    앱에서 글자 2개씩 겹쳐 자른 조각(bigram)으로 색인·검색 (pg_bigm 의 원리를 앱에서). 열 하나 추가
    D pg_trgm      PostgreSQL 기본 동봉 확장 (3글자 조각 유사도). 확장 설치 필요 — 여기서는 트랜잭션 안에서 만들고 되돌린다
- 정답: 06 평가셋의 expect_section 8문항 + keyword_questions.jsonl 12문항 = 20문항 (모두 문장 질문)
- 지표: 키워드 단독 상위 4개 안에 정답 섹션(hit@4), 결과 0건 수 / 하이브리드(RRF) hit@1·hit@4 (의미 검색 = bge-m3)

준비: python 04-rag/02_ingest.py   (rag.chunks 17조각)
실행: python 04-rag/05_korean_keyword.py
이 스크립트는 rag 테이블을 바꾸지 않는다 (C 는 TEMP 테이블, D 는 ROLLBACK).
"""

import json
import re
from pathlib import Path

import psycopg

from common import DATABASE_URL, embed, to_pgvector

HERE = Path(__file__).parent
ROLES = ["agent", "admin"]   # 정답 섹션 찾기만 본다 (권한 필터는 03·retriever 에서 확인)
K = 4

# ── 질문 ──────────────────────────────────────────────────
def load_questions() -> list[dict]:
    rows = [json.loads(l) for l in (HERE.parent / "06-eval-guardrail" / "eval_set.jsonl").read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("expect_section")]
    rows += [json.loads(l) for l in (HERE / "keyword_questions.jsonl").read_text().splitlines() if l.strip()]
    return rows


# ── 토큰 만들기 ───────────────────────────────────────────
WORD = re.compile(r"[가-힣]+|[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
# 긴 것부터 뗀다 ("에서" 를 "서" 보다 먼저). 어미("되나요" 등)까지 다 떼려면 형태소 분석기가 필요하다 → 조사만
PARTICLES = sorted(["은", "는", "이", "가", "을", "를", "에", "의", "도", "만", "로", "와", "과", "요",
                    "에서", "에게", "으로", "까지", "부터", "이나", "처럼", "보다", "하고", "이랑", "이면", "으면"],
                   key=len, reverse=True)


def words_simple(q: str) -> list[str]:
    """A: retriever.keyword_search 와 같은 규칙 (공백 → 양끝 문장부호 제거 → 2글자 이상, 글자·숫자·하이픈만)"""
    ws = [w.strip("?.!,~") for w in q.split()]
    return [w for w in ws if len(w) >= 2 and w.replace("-", "").isalnum()]


def strip_particle(w: str) -> str:
    for p in PARTICLES:
        if len(w) - len(p) >= 2 and w.endswith(p):
            return w[: -len(p)]
    return w


def words_stem(q: str) -> list[str]:
    """B: 한글 단어 끝 조사 떼기 (남는 게 2글자 이상일 때만)"""
    out = []
    for w in WORD.findall(q):
        w = strip_particle(w) if re.fullmatch(r"[가-힣]+", w) else w
        if len(w) >= 2:
            out.append(w)
    return list(dict.fromkeys(out))


def bigrams(text: str) -> list[str]:
    """C: 한글 덩어리는 2글자씩 겹쳐 자르고(환불은 → 환불, 불은), 영문·숫자는 통째로 (RT-07 → rt-07)"""
    out = []
    for w in WORD.findall(text):
        if re.fullmatch(r"[가-힣]+", w):
            out += [w[i:i + 2] for i in range(len(w) - 1)] if len(w) >= 2 else []
        else:
            out.append(w.lower())
    return out


def tsquery_or(terms: list[str], prefix: bool = False) -> str:
    # tsquery 문법 문자를 막으려고 각 단어를 작은따옴표로 감싼다 (값은 바인딩으로 넘어간다)
    return " | ".join("'" + t.replace("'", "") + "'" + (":*" if prefix else "") for t in terms)


# ── SQL ──────────────────────────────────────────────────
BASE = "FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id WHERE d.access_role = ANY(%(roles)s)"
SQL_TS = f"""SELECT c.id, c.section, ts_rank(c.content_tsv, q) AS s
             {BASE.replace('WHERE', ', to_tsquery(%(tsq)s::regconfig, %(text)s) AS q WHERE')} AND c.content_tsv @@ q
             ORDER BY s DESC LIMIT %(k)s"""
SQL_BIGRAM = f"""SELECT c.id, c.section, ts_rank(b.tsv, q) AS s
                 {BASE.replace('WHERE', 'JOIN chunk_bigram b ON b.id = c.id, to_tsquery(%(cfg)s::regconfig, %(text)s) AS q WHERE')}
                 AND b.tsv @@ q ORDER BY s DESC LIMIT %(k)s"""
SQL_TRGM = f"""SELECT c.id, c.section, s FROM (
                 SELECT c.id, c.section, (SELECT sum(word_similarity(w, c.content)) FROM unnest(%(words)s::text[]) w) AS s
                 {BASE}) c WHERE s > 0 ORDER BY s DESC LIMIT %(k)s"""
SQL_VECTOR = f"""SELECT c.id, c.section, 1 - (c.embedding <=> %(v)s::vector) AS s {BASE}
                 ORDER BY c.embedding <=> %(v)s::vector LIMIT %(k)s"""


def rows(conn, sql, **p) -> list[tuple[int, str]]:
    return [(r[0], r[1]) for r in conn.execute(sql, {"roles": ROLES, "k": K * 2, **p})]


def rrf(*lists: list[tuple[int, str]]) -> list[tuple[int, str]]:
    score: dict[tuple[int, str], float] = {}
    for lst in lists:
        for rank, item in enumerate(lst, start=1):
            score[item] = score.get(item, 0) + 1 / (60 + rank)
    return sorted(score, key=score.get, reverse=True)


def hit(results: list[tuple[int, str]], expect: str, n: int) -> bool:
    return any(expect in section for _, section in results[:n])


def main() -> None:
    qs = load_questions()
    vectors = embed([q["question"] for q in qs])
    with psycopg.connect(DATABASE_URL) as conn:
        # C: 2글자 조각 색인 (TEMP — 연결이 끝나면 사라진다)
        conn.execute("CREATE TEMP TABLE chunk_bigram (id bigint PRIMARY KEY, tsv tsvector)")
        for cid, content in conn.execute("SELECT id, content FROM rag.chunks").fetchall():
            conn.execute("INSERT INTO chunk_bigram VALUES (%s, to_tsvector('simple', %s))", (cid, " ".join(bigrams(content))))
        # D: pg_trgm — 트랜잭션 안에서 만들고 마지막에 ROLLBACK (공용 DB 에 확장을 남기지 않는다)
        conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

        methods = {
            "A simple": lambda q: rows(conn, SQL_TS, tsq="simple", text=tsquery_or(words_simple(q))) if words_simple(q) else [],
            "B 조사+접두어": lambda q: rows(conn, SQL_TS, tsq="simple", text=tsquery_or(words_stem(q), prefix=True)) if words_stem(q) else [],
            "C 2글자 조각": lambda q: rows(conn, SQL_BIGRAM, cfg="simple", text=tsquery_or(list(dict.fromkeys(bigrams(q))))) if bigrams(q) else [],
            "D pg_trgm": lambda q: rows(conn, SQL_TRGM, words=words_stem(q)) if words_stem(q) else [],
        }
        table = {m: {"kw_hit1": 0, "kw_hit4": 0, "kw_zero": 0, "kw_n": 0, "hy_hit1": 0, "hy_hit4": 0, "miss": []} for m in methods}
        vec = {"hit1": 0, "hit4": 0}
        for q, v in zip(qs, vectors):
            vr = rows(conn, SQL_VECTOR, v=to_pgvector(v))
            vec["hit1"] += hit(vr, q["expect_section"], 1)
            vec["hit4"] += hit(vr, q["expect_section"], K)
            for m, search in methods.items():
                kr = search(q["question"])
                t = table[m]
                t["kw_zero"] += not kr
                t["kw_hit4"] += hit(kr, q["expect_section"], K)
                t["kw_hit1"] += hit(kr, q["expect_section"], 1)
                t["kw_n"] += len(kr)
                hy = rrf(vr, kr)
                t["hy_hit1"] += hit(hy, q["expect_section"], 1)
                t["hy_hit4"] += hit(hy, q["expect_section"], K)
                if not hit(kr, q["expect_section"], K):
                    t["miss"].append(q["id"])
        conn.rollback()

    n = len(qs)
    print(f"문항 {n}개 (06 평가셋 {n - 12} + keyword_questions 12), 조각 17개, k={K}\n")
    print("| 방법 | 키워드 hit@1 | 키워드 hit@4 | 키워드 0건 | 키워드 평균 결과 수 (최대 8) | 하이브리드 hit@1 | 하이브리드 hit@4 |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    print(f"| (의미만) | - | - | - | - | {vec['hit1']}/{n} | {vec['hit4']}/{n} |")
    for m, t in table.items():
        print(f"| {m} | {t['kw_hit1']}/{n} | {t['kw_hit4']}/{n} | {t['kw_zero']} | {t['kw_n'] / n:.1f} | {t['hy_hit1']}/{n} | {t['hy_hit4']}/{n} |")
    print("\n키워드 단독 hit@4 를 놓친 문항")
    for m, t in table.items():
        print(f"  {m:<12} {', '.join(t['miss']) or '-'}")
    print("\n예: 질문 단어가 어떻게 바뀌나")
    sample = qs[0]["question"]
    print(f"  질문     {sample}")
    print(f"  A simple {words_simple(sample)}")
    print(f"  B 조사   {words_stem(sample)}")
    print(f"  C 2글자  {bigrams(sample)}")


if __name__ == "__main__":
    main()
