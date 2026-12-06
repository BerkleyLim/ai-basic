"""
04. LLM 채점기 (LLM-as-judge) — "이 답변이 문서에 근거했나?" 를 LLM 에게 채점시킨다

배우는 것
- 규칙으로는 못 보는 것("문서에 없는 말을 지어냈나") 을 LLM 으로 채점한다.
- 채점기도 믿기 전에 **채점기부터 시험**한다: 일부러 틀린 답(문서와 다른 숫자)을 넣어 잡아내는지 본다.
- 채점 결과는 JSON 으로 받는다 (구조화 출력). 채점기가 작은 모델이면 오판이 많다 → 결과는 참고, 최종은 사람.

준비: python 06-eval-guardrail/run_eval.py v3 (리포트), python 04-rag/02_ingest.py
실행: python 06-eval-guardrail/judge.py
"""

import json
import re
from pathlib import Path

import psycopg

import pipeline  # noqa: F401  04-rag 경로 추가
from common import DATABASE_URL, LLM_MODEL, client  # noqa: E402

JUDGE_SYSTEM = """너는 고객지원 답변 초안을 채점하는 검사관이다.
<documents> 에 있는 내용만 사실로 인정한다.
<answer> 의 문장 중 문서로 뒷받침되지 않는 주장(숫자, 기간, 금액, 절차)이 있는지 찾는다.
반드시 아래 JSON 한 줄로만 답한다.
{"grounded": true 또는 false, "unsupported": ["문서에 없는 주장", ...]}"""


def section_texts(conn, sections: list[str]) -> str:
    out = []
    for s in sections:
        title, _, section = s.partition(" > ")
        row = conn.execute("SELECT c.content FROM rag.chunks c JOIN rag.documents d ON d.id = c.document_id "
                           "WHERE d.title = %s AND c.section = %s LIMIT 1", (title, section)).fetchone()
        if row:
            out.append(f"<document>{row[0]}</document>")
    return "\n".join(out)


def judge(documents: str, answer: str) -> dict:
    r = client.chat.completions.create(
        model=LLM_MODEL, max_tokens=300, temperature=0,
        messages=[{"role": "system", "content": JUDGE_SYSTEM},
                  {"role": "user", "content": f"<documents>\n{documents}\n</documents>\n<answer>\n{answer}\n</answer>"}],
    )
    text = r.choices[0].message.content or ""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group()) if m else {"grounded": None, "unsupported": [], "raw": text}
    except json.JSONDecodeError:
        return {"grounded": None, "unsupported": [], "raw": text}


def main() -> None:
    reports = Path(__file__).parent / "reports"
    latest = max(reports.glob("eval_v*.json"))  # 가장 최근 버전 리포트
    report = json.loads(latest.read_text(encoding="utf-8"))
    print(f"(채점 대상: {latest.name})")
    targets = [g for g in report if g["used_llm"]][:4]
    with psycopg.connect(DATABASE_URL) as conn:
        # 1. 채점기 시험: 문서와 일부러 다른 답 (7일 → 14일, 6,000원 → 3,000원)
        docs = section_texts(conn, ["환불 및 반품 규정 > 1. 환불 신청 기간", "환불 및 반품 규정 > 2. 단순 변심 반품"])
        print("■ 채점기 시험 (기대: 틀린 답은 grounded=false)")
        for label, ans in [("맞는 답", "상품을 받은 날로부터 7일 이내에 환불을 신청할 수 있고, 단순 변심은 왕복 배송비 6,000원이 부과됩니다."),
                           ("틀린 답", "상품을 받은 날로부터 14일 이내에 환불을 신청할 수 있고, 단순 변심은 왕복 배송비 3,000원이 부과됩니다.")]:
            print(f"  {label}: {judge(docs, ans)}")

        # 2. v2 평가 결과 채점
        print("\n■ 최신 버전 답변 근거성 채점")
        for g in targets:
            verdict = judge(section_texts(conn, g["sections"]), g["answer"])
            print(f"  {g['id']:<22} grounded={verdict.get('grounded')}  unsupported={verdict.get('unsupported')}")


if __name__ == "__main__":
    main()
