"""4. 멀티턴 대화: LLM 은 이전 대화를 기억하지 못한다.

개념
- LLM API 는 stateless (REST 처럼 세션이 없다).
- 대화가 이어지는 것처럼 보이는 건, 매번 "이전 대화 전체"를 다시 보내기 때문.
- 그래서 대화가 길어질수록 입력 토큰(=비용)이 계속 늘어난다.
- 실서비스에서는 이 history 를 DB(PostgreSQL)에 저장해 두고 요청마다 불러온다.

실행: uv run python 01-llm-api/04_multiturn.py   (종료: 빈 줄 입력 또는 Ctrl+C)
"""

from common import DEFAULTS, client

history = []  # 대화 기록. 실서비스라면 DB 의 conversation_messages 테이블

while True:
    user_input = input("\n나: ").strip()
    if not user_input:
        break

    history.append({"role": "user", "content": user_input})

    response = client.beta.messages.create(
        **DEFAULTS,
        max_tokens=16000,
        system="너는 친절한 한국어 어시스턴트야. 짧게 답해.",
        messages=history,  # ← 매번 전체 기록을 보낸다
    )

    # 다음 요청 때 LLM 이 자기 답을 "기억"하도록 응답도 기록에 추가
    # (content 블록 그대로 넣어야 thinking 같은 블록도 보존된다)
    history.append({"role": "assistant", "content": response.content})

    answer = "".join(b.text for b in response.content if b.type == "text")
    print(f"AI: {answer}")
    print(f"   (이번 요청 입력 토큰: {response.usage.input_tokens} ← 대화가 길어질수록 증가)")
