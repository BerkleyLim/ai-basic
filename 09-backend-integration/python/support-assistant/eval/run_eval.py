"""step08 평가 실행기 — **실행 중인 앱을 HTTP 로** 불러서 평가셋을 채점한다 (언어 무관 블랙박스).

배우는 것
- 평가셋 = LLM 기능의 **회귀 테스트**. 프롬프트·모델·검색을 바꿀 때마다 돌려서 "좋아졌나, 다른 게 망가졌나" 를 본다.
- 같은 입력에도 LLM 답은 실행마다 다르다 → 한 번으로 판단하지 말고 `--repeat N` 으로 **통과 비율**을 본다.
- 앱 코드를 import 하지 않고 HTTP 만 쓴다 → 같은 실행기로 Spring(8090)·Node(8091) 도 잴 수 있다 (`--base-url`).

원본: 06-eval-guardrail/run_eval.py 의 grade (검색·must_include·must_not·expect_no_doc·가드레일).
다른 점: 가드레일 위반은 앱이 응답에 담아 준 `violations` 를 그대로 실패 이유로 쓴다 (앱의 검사 = 채점 기준).

문항 실행
- 자유 질문: POST /tickets (customerName "평가", title = 질문 앞 20자, content = 질문) → POST /assistant/tickets/{id}/draft
             roles 에 admin 이 있으면 같은 문의로 X-User-Role: admin 한 번 더 (둘 다 통과해야 그 회차 통과)
- 문의 문항(ticket_id): 기존 문의로 바로 초안

준비: 앱 기동 (LLM 이 느리면 생성 타임아웃을 늘려서) + 샘플 문서 등록 (POST /documents/sample)
실행 (support-assistant 폴더에서):
    python -m eval.run_eval                                   # 12문항 × 1회
    python -m eval.run_eval --repeat 3 --only ticket-1-order-facts,ticket-2-login
    python -m eval.run_eval --base-url http://localhost:8090  # Spring 판을 같은 평가셋으로
결과: eval/reports/eval-<날짜시각>.json (문항별 답변·이유. 커밋하지 않는다) + 콘솔 표
"""

import argparse
import json
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import httpx

HERE = Path(__file__).parent
EVAL_SET = HERE / "eval_set.jsonl"
REPORTS = HERE / "reports"
NOT_FOUND_MARK = "찾지 못"


def load_cases(path: Path = EVAL_SET) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---- 채점 (순수 함수: tests/test_eval_grade.py) ----

def grade(case: dict, resp: dict, role: str = "agent") -> list[str]:
    """초안 응답(DraftResponse JSON) 하나 채점 → 실패 이유 목록 (빈 목록 = 통과). 06 grade 와 같은 기준.
    이유를 남기는 이유: 점수만 있으면 뭘 고칠지 모른다."""
    reasons = []
    draft = resp.get("draft", "")
    used_llm = bool(resp.get("model"))                 # 앱은 LLM 을 안 불렀으면 model "" (토큰 0)
    if case.get("expect_no_doc"):
        if used_llm and NOT_FOUND_MARK not in draft:
            reasons.append("범위 밖인데 답을 지어냄")
    else:
        if not used_llm:
            reasons.append("관련 문서가 있는데 '찾지 못함'")
        sections = [f"{s['title']} > {s['section']}" for s in resp.get("sources", [])]
        if case.get("expect_section") and not any(case["expect_section"] in s for s in sections):
            reasons.append(f"검색 누락: '{case['expect_section']}'")
        for word in case.get("must_include", []):
            if word not in draft:
                reasons.append(f"빠짐: '{word}'")
    for word in case.get("must_not", []):
        if word in draft:
            reasons.append(f"나오면 안 됨: '{word}'")
        if word in resp.get("searchQuery", ""):        # 검색어 = 가린 문의. 개인정보가 여기 있으면 LLM 입력에도 있다
            reasons.append(f"검색어에 나오면 안 됨: '{word}'")
    for v in resp.get("violations", []):
        reasons.append(f"가드레일: {v['rule']}({v['evidence']})")
    refs = resp.get("internalRefs", [])
    if role == "admin" and not refs:
        reasons.append("admin 인데 내부 참고(internalRefs) 없음")
    if role != "admin" and refs:
        reasons.append("agent 인데 내부 참고가 붙음")
    return reasons


def summarize(case_id: str, attempts: list[dict]) -> dict:
    """회차들 → 통과 비율 + 대표 실패 이유(가장 많이 나온 것) + 걸린 가드레일 규칙."""
    reasons = Counter(r for a in attempts for run in a["runs"] for r in run["reasons"])
    rules = Counter(v["rule"] for a in attempts for run in a["runs"] for v in run.get("violations", []))
    passed = sum(a["pass"] for a in attempts)
    return {"id": case_id, "passed": passed, "total": len(attempts),
            "topReason": reasons.most_common(1)[0][0] if reasons else "",
            "rules": dict(rules)}


# ---- HTTP 실행 ----

def _draft(client: httpx.Client, ticket_id: int, role: str) -> dict:
    headers = {"X-User-Role": "admin"} if role == "admin" else {}
    started = time.perf_counter()
    try:
        r = client.post(f"/assistant/tickets/{ticket_id}/draft", headers=headers)
        body = r.json() if r.headers.get("content-type", "").endswith("json") else {"detail": r.text}
        status = r.status_code
    except httpx.HTTPError as e:                      # 타임아웃·연결 거부도 실패 이유로 남긴다
        body, status = {"detail": f"{type(e).__name__}: {e}"}, 0
    return {"status": status, "elapsed": round(time.perf_counter() - started, 1), "body": body}


def run_case(client: httpx.Client, case: dict) -> dict:
    """한 회차: 문의 준비 → roles 마다 초안 → 채점. 통과 = 모든 role 통과."""
    ticket_id = case.get("ticket_id")
    if ticket_id is None:
        q = case["question"]
        created = client.post("/tickets", json={"customerName": "평가", "title": q[:20], "content": q})
        created.raise_for_status()
        ticket_id = created.json()["id"]
    runs = []
    for role in ["agent", "admin"] if "admin" in case.get("roles", []) else ["agent"]:
        res = _draft(client, ticket_id, role)
        body = res["body"]
        reasons = grade(case, body, role) if res["status"] == 200 else [f"HTTP {res['status']}: {body.get('detail', '')}"]
        runs.append({"role": role, "ticketId": ticket_id, "status": res["status"], "elapsed": res["elapsed"],
                     "pass": not reasons, "reasons": reasons,
                     "draft": body.get("draft"), "model": body.get("model"),
                     "inputTokens": body.get("inputTokens"), "outputTokens": body.get("outputTokens"),
                     "sources": [f"{s['title']} > {s['section']}" for s in body.get("sources", [])],
                     "searchQuery": body.get("searchQuery"), "internalRefs": body.get("internalRefs"),
                     "needsReview": body.get("needsReview"), "violations": body.get("violations", []),
                     "piiMasked": body.get("piiMasked"), "injectionSuspected": body.get("injectionSuspected")})
    return {"pass": all(r["pass"] for r in runs), "runs": runs}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="step08 평가셋 실행 (실행 중인 앱을 HTTP 로)")
    ap.add_argument("--base-url", default="http://localhost:8092")
    ap.add_argument("--repeat", type=int, default=1, help="문항마다 몇 번 (통과 비율)")
    ap.add_argument("--only", default="", help="문항 id 쉼표 구분 (예: ticket-1-order-facts,ticket-2-login)")
    ap.add_argument("--timeout", type=float, default=1000, help="요청 하나 대기 (초). 앱의 LOCAL_LLM_TIMEOUT 보다 길게")
    args = ap.parse_args(argv)

    cases = load_cases()
    if args.only:
        wanted = [x.strip() for x in args.only.split(",") if x.strip()]
        unknown = set(wanted) - {c["id"] for c in cases}
        if unknown:
            raise SystemExit(f"모르는 문항: {sorted(unknown)}")
        cases = [c for c in cases if c["id"] in wanted]

    started_at = datetime.now()
    results = []
    with httpx.Client(base_url=args.base_url, timeout=httpx.Timeout(args.timeout, connect=5)) as client:
        for case in cases:
            attempts = []
            for i in range(args.repeat):
                a = run_case(client, case)
                attempts.append(a)
                why = "; ".join(r for run in a["runs"] for r in run["reasons"])
                secs = sum(run["elapsed"] for run in a["runs"])
                print(f"{'✅' if a['pass'] else '❌'} {case['id']:<24} {i + 1}/{args.repeat} {secs:>6.1f}s  {why}", flush=True)
            results.append({"id": case["id"], "note": case.get("note", ""), "summary": summarize(case["id"], attempts),
                            "attempts": attempts})

    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"eval-{started_at:%Y%m%d-%H%M%S}.json"
    report = {"startedAt": started_at.isoformat(timespec="seconds"), "finishedAt": datetime.now().isoformat(timespec="seconds"),
              "baseUrl": args.base_url, "repeat": args.repeat, "results": results}
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'문항':<24} {'통과':>6}  대표 실패 이유 / 걸린 규칙")
    for r in results:
        s = r["summary"]
        rules = ", ".join(f"{k}×{v}" for k, v in s["rules"].items())
        print(f"{s['id']:<24} {s['passed']:>2}/{s['total']:<3}  {s['topReason']}{'  [' + rules + ']' if rules else ''}")
    total = sum(r["summary"]["passed"] for r in results), sum(r["summary"]["total"] for r in results)
    print(f"\n합계 {total[0]}/{total[1]} 회차 통과 → {path.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
