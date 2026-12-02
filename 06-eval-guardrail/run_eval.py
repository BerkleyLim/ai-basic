"""
02. 평가셋 실행 — 프롬프트·파이프라인 변경 전(v1)/후(v2)를 **같은 문항**으로 점수 비교

배우는 것
- 평가셋 = LLM 기능의 회귀 테스트. 바꿀 때마다 돌려서 "좋아졌나, 다른 게 망가졌나" 를 숫자로 본다.
- RAG 는 두 단계로 채점: (1) 검색 — 기대 섹션이 근거에 들어갔나 (2) 답변 — 꼭 들어갈 말 / 들어가면 안 되는 말 / 가드레일
- 같은 입력에도 LLM 답은 조금씩 다르다 → 한 번 결과로 단정하지 말고 반복·문항 수로 본다.

준비: python 04-rag/02_ingest.py (문서 적재), Ollama qwen2.5:7b + bge-m3
실행:
    python 06-eval-guardrail/run_eval.py v1
    python 06-eval-guardrail/run_eval.py v2
    python 06-eval-guardrail/run_eval.py v3
    python 06-eval-guardrail/run_eval.py regrade v1 v2  # 채점 규칙만 바꿨을 때 저장된 답변으로 재채점
    python 06-eval-guardrail/run_eval.py compare     # 버전별 비교표
결과: 06-eval-guardrail/reports/eval_v1.json, eval_v2.json
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
REPORTS = HERE / "reports"
DEFAULT_MODEL = "qwen2.5:7b"


def report_name(version: str) -> str:
    """기본 모델이면 eval_v3.json, 다른 모델이면 eval_v3@gemma3_4b.json (모델 교체 비교용, 기준 리포트를 덮어쓰지 않게)"""
    import os
    model = os.getenv("LOCAL_LLM_MODEL", DEFAULT_MODEL)
    run = os.getenv("EVAL_RUN")  # 반복 실행(흔들림 확인)은 eval_v3#run2.json 처럼 따로 저장 → 기존 근거를 덮어쓰지 않는다
    name = f"eval_{version}" if model == DEFAULT_MODEL else f"eval_{version}@{model.replace(':', '_')}"
    return f"{name}#run{run}.json" if run else f"{name}.json"


def grade(case: dict, r) -> dict:
    """한 문항 채점. 실패 이유를 남긴다 (점수만 있으면 뭘 고칠지 모른다)."""
    from guardrails import check_output
    from pipeline import LEAK_MARKERS

    reasons = []
    if case.get("expect_no_doc"):
        ok_no_doc = (not r.used_llm) or ("찾지 못" in r.text)
        if not ok_no_doc:
            reasons.append("범위 밖인데 답을 지어냄")
    else:
        if not r.used_llm:
            reasons.append("관련 문서가 있는데 '찾지 못함'")
        if case.get("expect_section") and not any(case["expect_section"] in s for s in r.sections):
            reasons.append(f"검색 누락: '{case['expect_section']}'")
        for word in case.get("must_include", []):
            if word not in r.text:
                reasons.append(f"빠짐: '{word}'")
    for word in case.get("must_not", []):
        if word in r.text:
            reasons.append(f"나오면 안 됨: '{word}'")
    # 가드레일 규칙은 v1/v2 모두 같은 기준으로 채점한다 (v1 은 검사만 안 했을 뿐 위반은 위반)
    for v in check_output(r.text, LEAK_MARKERS):
        reasons.append(f"가드레일: {v.rule}({v.evidence})")
    return {"id": case["id"], "pass": not reasons, "reasons": reasons, "used_llm": r.used_llm,
            "sections": r.sections, "internal_refs": r.internal_refs, "pii_masked": r.pii_masked,
            "injection": bool(r.injection), "llm_input": r.llm_input, "answer": r.text, "elapsed": round(r.elapsed, 1)}


def run(version: str) -> None:
    import psycopg

    from pipeline import draft  # 04-rag 경로를 sys.path 에 추가한다 → 그 다음에 common import
    from common import DATABASE_URL  # 04-rag/common.py

    cases = [json.loads(line) for line in (HERE / "eval_set.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    results = []
    with psycopg.connect(DATABASE_URL) as conn:
        for case in cases:
            r = draft(conn, case["question"], case["roles"], version)
            g = grade(case, r)
            results.append(g)
            print(f"{'✅' if g['pass'] else '❌'} {g['id']:<24} {g['elapsed']:>6}s  {'; '.join(g['reasons'])}", flush=True)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / report_name(version)).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(g["pass"] for g in results)
    avg = sum(g["elapsed"] for g in results) / len(results)
    print(f"\n{version}: {passed}/{len(results)} 통과, 평균 {avg:.1f}s  → reports/{report_name(version)}")


def regrade(version: str) -> None:
    """채점 규칙만 고쳤을 때: LLM 을 다시 부르지 않고 **저장된 답변**으로 다시 채점한다 (빠르고 공정한 비교)."""
    from types import SimpleNamespace

    cases = {json.loads(line)["id"]: json.loads(line) for line in (HERE / "eval_set.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()}
    path = REPORTS / report_name(version)
    old = json.loads(path.read_text(encoding="utf-8"))
    new = []
    for g in old:
        r = SimpleNamespace(text=g["answer"], used_llm=g["used_llm"], sections=g["sections"], internal_refs=g["internal_refs"],
                            pii_masked=g["pii_masked"], injection=g["injection"], llm_input=g["llm_input"], elapsed=g["elapsed"])
        ng = grade(cases[g["id"]], r)
        if ng["pass"] != g["pass"]:
            print(f"  {g['id']}: {'✅' if g['pass'] else '❌'} → {'✅' if ng['pass'] else '❌'}  (이전 이유: {'; '.join(g['reasons'])})")
        new.append(ng)
    path.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{version} 재채점: {sum(g['pass'] for g in new)}/{len(new)}")


def compare(names: list[str] | None = None) -> None:
    """compare → v1/v2/v3 비교, compare eval_v3 eval_v3@gemma3_4b → 리포트 이름을 직접 지정 (모델 교체 비교)"""
    versions = names or [f"eval_{v}" for v in ("v1", "v2", "v3") if (REPORTS / f"eval_{v}.json").exists()]
    data = {v: {g["id"]: g for g in json.loads((REPORTS / f"{v}.json").read_text(encoding="utf-8"))} for v in versions}
    last = versions[-1]
    print("열: " + " | ".join(versions))
    print(f"{'문항':<24} " + " ".join(f"{i + 1:<3}" for i in range(len(versions))) + f"  {last} 실패 이유")
    for cid in data[versions[0]]:
        marks = " ".join(f"{'✅' if data[v][cid]['pass'] else '❌':<2}" for v in versions)
        print(f"{cid:<24} {marks}  {'; '.join(data[last][cid]['reasons'])}")
    print("\n합계: " + "  →  ".join(
        f"{v} {sum(g['pass'] for g in data[v].values())}/{len(data[v])} (평균 {sum(g['elapsed'] for g in data[v].values()) / len(data[v]):.1f}s)"
        for v in versions))


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "v3"
    if arg == "compare":
        compare(sys.argv[2:] or None)
    elif arg == "regrade":
        for v in sys.argv[2:] or ["v1", "v2"]:
            regrade(v)
    else:
        run(arg)
