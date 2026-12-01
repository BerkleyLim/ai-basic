"""[정답] 실습 4 (실험): 툴 description 이 LLM 의 툴 선택을 바꾼다

배경: LLM 은 툴의 **이름과 description 만 보고** 어떤 툴을 쓸지 고른다. 코드는 안 본다.
      → description 은 API 문서이자 프롬프트다.

정답본: 설명 예시 (정답은 하나가 아니다)
할 일: TODO 에 "나쁜 설명" 과 "좋은 설명" 을 써 넣고, 같은 질문들에 LLM 이 고르는 툴을 비교한다.
       (정답 없음. 결과표를 보고 왜 그렇게 골랐는지 README 관찰에 적어 보기)
실행: python 02-tool-calling-mcp/practice/solutions/ex04_tool_description.py
"""

import os

from openai import OpenAI

llm = OpenAI(base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"), api_key="ollama")
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")

# 툴 이름도 일부러 애매하게 둔다 (이름만으로는 구분이 어렵게)
DESCRIPTIONS = {
    "나쁜 설명": {
        "lookup_a": "조회한다.",
        "lookup_b": "조회한다.",
    },
    "좋은 설명": {
        "lookup_a": "고객 문의 1건을 문의 ID 로 조회한다. 문의 제목, 내용, 상태를 돌려준다. 'N번 문의' 를 물을 때 사용.",
        "lookup_b": "고객 이름으로 그 고객의 주문 목록과 배송 상태를 조회한다. 주문, 구매 내역, 배송을 물을 때 사용.",
    },
}

QUESTIONS = [
    "3번 문의 내용 보여줘",               # 기대: lookup_a
    "김민수 고객 배송 어떻게 됐어?",       # 기대: lookup_b
    "이지은 고객이 뭐 샀는지 알려줘",      # 기대: lookup_b
]


def make_tools(desc: dict) -> list[dict]:
    return [
        {"type": "function", "function": {"name": "lookup_a", "description": desc["lookup_a"],
                                          "parameters": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}}},
        {"type": "function", "function": {"name": "lookup_b", "description": desc["lookup_b"],
                                          "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}},
    ]


for label, desc in DESCRIPTIONS.items():
    print(f"\n== {label} ==")
    for q in QUESTIONS:
        r = llm.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": q}], tools=make_tools(desc))
        calls = r.choices[0].message.tool_calls or []
        chosen = ", ".join(f"{c.function.name}({c.function.arguments})" for c in calls) or "(툴 안 씀)"
        print(f"- {q:<24} → {chosen}")

# 도전: 같은 실험을 3번 반복해 보기. 매번 같은 툴을 고르나? (LLM 은 확률적이다 → 평가셋이 필요한 이유, 06 단계)
