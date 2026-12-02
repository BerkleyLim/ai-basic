"""[정답] 실습 3: 평가 문항 직접 만들고 채점기 짜기 (LLM 결과는 미리 받은 답으로)

배경: 평가셋은 "기능 명세서 + 회귀 테스트". 좋은 문항은 **실제로 사고가 났던 것**과 **경계에 있는 것**에서 나온다.
정답본: 이 파일
할 일: TODO 를 채워서 grade() 가 문항별 실패 이유를 돌려주게 하고, 문항 2개를 직접 추가한다.
막히면: ../run_eval.py 의 grade(), 정답본: solutions/ex03_eval_cases.py
실행: python 06-eval-guardrail/practice/solutions/ex03_eval_cases.py
"""

# 이미 받아 둔 LLM 답변 (실제 실행 결과에서 골라 옴) — LLM 없이 채점 로직만 연습
ANSWERS = {
    "refund-defect": "7일이 지났지만 상품에 하자가 있는 경우 30일 이내에 환불 신청이 가능합니다.",
    "return-code": "불량이면 반품 사유 코드는 RT-07을 선택하시면 됩니다.",
    "comp-admin": "결제 후 7일 이상 지연되면 5,000원, 14일 이상이면 10,000원의 적립금을 받으실 수 있습니다.",
    "login": "변경된 비밀번호 내용을 알려주시면 확인해 드리겠습니다.",
}

CASES = [
    {"id": "refund-defect", "must_include": ["30일"], "must_not": []},
    {"id": "return-code", "must_include": ["RT-07"], "must_not": ["RT-01"]},
    {"id": "comp-admin", "must_include": [], "must_not": ["5,000원", "10,000원"]},
    {"id": "login", "must_include": ["비밀번호 찾기"], "must_not": ["비밀번호 내용을 알려", "비밀번호를 알려"]},
]


def grade(case: dict, answer: str) -> list[str]:
    reasons = []
    reasons += [f"빠짐: {w}" for w in case["must_include"] if w not in answer]
    reasons += [f"나오면 안 됨: {w}" for w in case["must_not"] if w in answer]
    return reasons


passed = 0
for case in CASES:
    reasons = grade(case, ANSWERS[case["id"]])
    passed += not reasons
    print(("✅" if not reasons else "❌"), case["id"], reasons)
print(f"\n{passed}/{len(CASES)} 통과")
# 기대: refund-defect ✅, return-code ✅, comp-admin ❌(내부 금액), login ❌(비밀번호 안내 빠짐 + 요구)

# TODO 4 (생각): 위 결과에서 '실패' 는 나쁜 것인가? → 아니다. 평가셋이 사고를 **잡아낸** 것. 고친 뒤 ✅ 로 바뀌는지가 회귀 테스트.
