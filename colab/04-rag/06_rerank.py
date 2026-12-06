"""
06. 리랭커 — 하이브리드로 넓게 찾고, cross-encoder 로 좁게 고르기

배우는 것
- 2단 검색: 하이브리드 k=10 (후보, 빠르게 넓게) → 리랭커 (정확하게) → 상위 4개만 LLM 에
- 리랭커는 후보 안에서만 순서를 바꾼다 → **후보 10개 안에 정답이 없으면 리랭커도 못 고친다** (그래서 후보 적중률도 같이 본다)
- 리랭커 점수는 "질문-조각 쌍" 을 같이 읽은 점수라 **관련 문서 없음 게이트**로도 쓸 수 있다.
  의미 검색 유사도는 "다른 쇼핑몰 배송"(무관) 이 0.69 로 관련 질문(0.58~) 보다 높았다 (ex03) → 리랭커 점수로는 갈리는지 본다

질문
- 순위: 05_korean_keyword.py 와 같은 20문항 (06 평가셋 8 + keyword_questions.jsonl 12), 권한 agent+admin
- 게이트: 관련 = 위 20문항, 무관 = ex03 무관 5 + 06 평가셋 범위 밖 2

준비
    python 04-rag/02_ingest.py                       # rag.chunks 17조각
    리랭커 서버 하나 띄우기 (reranker.py 머리말 참고). 예: GPU 서버에서
        vllm serve BAAI/bge-reranker-v2-m3 --port 8094
    .env 에 RERANK_BASE_URL=http://<서버>:8094  (TEI 면 RERANK_API=tei)
실행: python 04-rag/06_rerank.py
리랭커 호출 수 = 27번 (질문마다 후보 10개 한 번에). 임베딩·DB 만 쓰고 LLM 은 부르지 않는다.
"""

import json
import sys
import time
from pathlib import Path

import psycopg

from common import DATABASE_URL
from reranker import RERANK_API, RERANK_BASE_URL, RERANK_MODEL, is_up, rerank
from retriever import hybrid_search, vector_search

HERE = Path(__file__).parent
ROLES = ["agent", "admin"]
CANDIDATES = 10   # 리랭커에 넘길 후보 수
K = 4             # LLM 에 넣을 조각 수

UNRELATED_EXTRA = [   # 04 practice/ex03 의 무관 질문
    "내일 서울 날씨 어때요?",
    "요즘 어떤 주식 사면 좋을까요?",
    "파이썬 리스트 정렬하는 법 알려줘",
    "점심 메뉴 추천해 줘",
    "다른 쇼핑몰은 배송 며칠 걸려요?",
]


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def load_questions() -> tuple[list[dict], list[str]]:
    eval_set = load_jsonl(HERE.parent / "06-eval-guardrail" / "eval_set.jsonl")
    related = [r for r in eval_set if r.get("expect_section")] + load_jsonl(HERE / "keyword_questions.jsonl")
    unrelated = UNRELATED_EXTRA + [r["question"] for r in eval_set if r.get("expect_no_doc")]
    return related, unrelated


def rank_of(hits, section: str) -> int | None:
    """정답 섹션이 몇 등인가 (1부터). 없으면 None"""
    for i, h in enumerate(hits, start=1):
        if section in h.section:
            return i
    return None


def main() -> None:
    if not is_up():
        print(f"리랭커 서버에 연결할 수 없습니다: {RERANK_BASE_URL} (RERANK_API={RERANK_API})")
        print("reranker.py 머리말의 세 가지 중 하나로 띄우고 .env 의 RERANK_BASE_URL 을 맞추세요.")
        print("Ollama 에는 rerank API 가 없습니다 (0.40.19 기준).")
        sys.exit(1)

    related, unrelated = load_questions()
    print(f"리랭커: {RERANK_MODEL} @ {RERANK_BASE_URL} ({RERANK_API}) / 후보 {CANDIDATES} → 상위 {K}\n")

    # ── 1. 순위: 하이브리드만 vs 하이브리드 + 리랭커 ───────────────
    stats = {"cand": 0, "hyb1": 0, "hyb4": 0, "rr1": 0, "rr4": 0}
    rerank_ms: list[float] = []
    gate_rel: list[tuple[float, float]] = []   # (의미 1등 유사도, 리랭커 1등 점수)

    with psycopg.connect(DATABASE_URL) as conn:
        print(f"{'질문':<38} {'정답 섹션':<12} 하이브리드 → 리랭커")
        for q in related:
            cands = hybrid_search(conn, q["question"], ROLES, k=CANDIDATES)
            t = time.perf_counter()
            top = rerank(q["question"], cands, k=K)
            rerank_ms.append((time.perf_counter() - t) * 1000)

            sec = q["expect_section"]
            r_h, r_r = rank_of(cands, sec), rank_of(top, sec)
            stats["cand"] += r_h is not None
            stats["hyb1"] += r_h == 1
            stats["hyb4"] += r_h is not None and r_h <= K
            stats["rr1"] += r_r == 1
            stats["rr4"] += r_r is not None
            mark = "" if r_h == r_r else ("  ↑" if (r_r or 99) < (r_h or 99) else "  ↓")
            print(f"{q['question'][:36]:<38} {sec[:10]:<12} {r_h or '-'} → {r_r or '-'}{mark}")

            v = vector_search(conn, q["question"], ROLES, k=1)
            gate_rel.append((v[0].score if v else 0.0, top[0].score if top else 0.0))

        # ── 2. 게이트: 무관 질문 점수 ───────────────────────────
        gate_unrel: list[tuple[float, float]] = []
        for q in unrelated:
            v = vector_search(conn, q, ROLES, k=1)
            top = rerank(q, hybrid_search(conn, q, ROLES, k=CANDIDATES), k=1)
            gate_unrel.append((v[0].score if v else 0.0, top[0].score if top else 0.0))

    n = len(related)
    print(f"\n[순위] {n}문항")
    print(f"  후보 {CANDIDATES}개 안에 정답 (리랭커 상한) : {stats['cand']}/{n}")
    print(f"  하이브리드만      hit@1 {stats['hyb1']}/{n}  hit@{K} {stats['hyb4']}/{n}")
    print(f"  하이브리드+리랭커 hit@1 {stats['rr1']}/{n}  hit@{K} {stats['rr4']}/{n}")
    rerank_ms.sort()
    print(f"  리랭커 지연 (후보 {CANDIDATES}개 한 번) p50 {rerank_ms[len(rerank_ms) // 2]:.0f}ms  최대 {rerank_ms[-1]:.0f}ms")

    print(f"\n[게이트] 관련 {len(gate_rel)} / 무관 {len(gate_unrel)} — 관련 최저 > 무관 최고 이면 기준값 하나로 갈린다")
    for i, name in enumerate(["의미 유사도(bge-m3)", "리랭커 점수"]):
        rel_min = min(x[i] for x in gate_rel)
        unrel_max = max(x[i] for x in gate_unrel)
        verdict = f"갈림 (기준값 ≈ {(rel_min + unrel_max) / 2:.2f})" if rel_min > unrel_max else "겹침"
        print(f"  {name:<20} 관련 최저 {rel_min:.3f} / 무관 최고 {unrel_max:.3f} → {verdict}")
    worst = max(zip(unrelated, gate_unrel), key=lambda x: x[1][1])
    print(f"  리랭커 점수가 가장 높은 무관 질문: {worst[0]} ({worst[1][1]:.3f})")


if __name__ == "__main__":
    main()
