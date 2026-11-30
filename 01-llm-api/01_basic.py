"""1. 기본 호출: 질문 하나 보내고 답 받기 + 토큰 사용량 확인.

개념
- LLM 은 외부 HTTP API 다. 텍스트를 보내면 텍스트가 돌아온다.
- system   : LLM 의 역할/규칙 (모든 대화에 고정으로 붙음)
- messages : 대화 내용. role 은 "user"(사용자) 또는 "assistant"(LLM)
- max_tokens : 답변 최대 길이(토큰). 넘으면 중간에 잘린다.
- 비용은 입력 토큰 + 출력 토큰으로 계산된다.

실행: uv run python 01-llm-api/01_basic.py
"""

from common import DEFAULTS, client

response = client.beta.messages.create(
    **DEFAULTS,  # model, effort 등 공통 옵션 펼쳐 넣기 (Java 의 builder 공통 설정 같은 것)
    max_tokens=16000,
    system="너는 백엔드 개발자를 돕는 시니어 엔지니어야. 한국어로 짧게 답해.",
    messages=[{"role": "user", "content": "REST API와 gRPC 차이를 3줄로 설명해줘."}],
)

# stop_reason: 답변이 왜 끝났는지
#   end_turn   : 정상 종료
#   max_tokens : 길이 제한에 걸려 잘림 → max_tokens 늘리기
#   refusal    : 안전 필터에 의해 거절
if response.stop_reason == "refusal":
    print("요청이 거절됨:", response.stop_details)
else:
    # content 는 문자열이 아니라 "블록 리스트" 다.
    # (text 외에도 thinking, tool_use 같은 블록이 올 수 있어서) → text 블록만 골라 출력
    for block in response.content:
        if block.type == "text":
            print(block.text)

print("\n--- usage (비용 계산 기준) ---")
print("input tokens :", response.usage.input_tokens)   # 보낸 것 (system + messages)
print("output tokens:", response.usage.output_tokens)  # 받은 것 (보통 입력보다 단가가 비쌈)
print("stop_reason  :", response.stop_reason)
