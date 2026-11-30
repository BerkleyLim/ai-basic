"""2. 스트리밍: 토큰이 생성되는 대로 바로 출력.

개념
- LLM 은 답을 토큰 단위로 하나씩 만든다.
- 일반 호출: 답이 "다 완성될 때까지" 기다렸다가 한 번에 받음 → 긴 답이면 수십 초 빈 화면
- 스트리밍:   만들어지는 대로 조금씩 받음 → 1초 안에 첫 글자 표시 (ChatGPT 타이핑 효과)
- 채팅 UI 라면 거의 항상 스트리밍을 쓴다.

실행: uv run python 01-llm-api/02_stream.py
"""

from common import DEFAULTS, client

# with 블록 = Java 의 try-with-resources. 끝나면 연결을 자동으로 닫는다.
with client.beta.messages.stream(
    **DEFAULTS,
    max_tokens=64000,  # 스트리밍은 타임아웃 걱정이 적어서 넉넉하게
    messages=[{"role": "user", "content": "Docker 컨테이너와 VM의 차이를 설명해줘."}],
) as stream:
    # text_stream: 텍스트 조각이 도착할 때마다 하나씩 나온다
    for text in stream.text_stream:
        print(text, end="", flush=True)  # flush: 버퍼에 쌓지 말고 즉시 화면에 출력

    # 스트림이 끝난 뒤 완성된 전체 메시지 (usage, stop_reason 확인용)
    final = stream.get_final_message()

print(f"\n\n--- stop_reason: {final.stop_reason}, output tokens: {final.usage.output_tokens} ---")
