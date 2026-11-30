"""1. 기본 호출: 질문 하나 보내고 답 받기 + 토큰 사용량 확인."""

from common import DEFAULTS, client

response = client.beta.messages.create(
    **DEFAULTS,
    max_tokens=16000,
    system="너는 백엔드 개발자를 돕는 시니어 엔지니어야. 한국어로 짧게 답해.",
    messages=[{"role": "user", "content": "REST API와 gRPC 차이를 3줄로 설명해줘."}],
)

if response.stop_reason == "refusal":
    print("요청이 거절됨:", response.stop_details)
else:
    # content 는 블록 리스트 (text, thinking, tool_use ...) -> text 만 출력
    for block in response.content:
        if block.type == "text":
            print(block.text)

print("\n--- usage ---")
print("input tokens :", response.usage.input_tokens)
print("output tokens:", response.usage.output_tokens)
