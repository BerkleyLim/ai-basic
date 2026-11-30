"""2. 스트리밍: 토큰이 생성되는 대로 바로 출력 (채팅 UI의 기본)."""

from common import DEFAULTS, client

with client.beta.messages.stream(
    **DEFAULTS,
    max_tokens=64000,
    messages=[{"role": "user", "content": "Docker 컨테이너와 VM의 차이를 설명해줘."}],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)

    final = stream.get_final_message()

print(f"\n\n--- stop_reason: {final.stop_reason}, output tokens: {final.usage.output_tokens} ---")
