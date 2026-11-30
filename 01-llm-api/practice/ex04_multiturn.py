"""실습 4: 멀티턴 + 대화 기록 관리

할 일: 대화 기록을 유지하는 챗봇을 만들고, 기록을 최근 N턴만 남기는 기능을 추가한다.
막히면: ../04_multiturn.py 참고
실행: uv run python 01-llm-api/practice/ex04_multiturn.py
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from common import DEFAULTS, client

MAX_TURNS = 3  # 최근 3턴(= user+assistant 쌍 3개)만 유지
history = []

while True:
    user_input = input("\n나: ").strip()
    if not user_input:
        break

    # TODO 1: history 에 user 메시지 추가

    # TODO 2: client.beta.messages.create 호출 (messages=history)

    # TODO 3: 응답을 history 에 assistant 로 추가 (content=response.content)

    # TODO 4: 답변 텍스트와 input_tokens 출력

    # TODO 5: history 가 MAX_TURNS * 2 를 넘으면 앞에서부터 잘라내기
    #   주의: 항상 user 메시지로 시작해야 한다 (assistant 로 시작하면 API 에러)
    pass

# 생각해보기: 오래된 대화를 그냥 버리면 무엇을 잃는가? → 요약해서 system 에 넣는 방법은?
