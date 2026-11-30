"""실습 1: 기본 호출

할 일: TODO 를 채워서 실행되게 만든다.
막히면: ../01_basic.py 참고 (정답 코드)
실행: uv run python 01-llm-api/practice/ex01_basic.py
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))  # common.py import 용

from common import DEFAULTS, client

# TODO 1: system 프롬프트를 직접 써보기
#   예) "너는 Spring Boot 전문가야. 초보자에게 비유를 들어 설명해."
SYSTEM_PROMPT = "TODO"

# TODO 2: 궁금한 질문 하나 쓰기
QUESTION = "TODO"

response = client.beta.messages.create(
    **DEFAULTS,
    max_tokens=16000,
    system=SYSTEM_PROMPT,
    # TODO 3: messages 리스트 만들기. role 은 "user", content 는 QUESTION
    messages=[],
)

# TODO 4: response.content 에서 type 이 "text" 인 블록의 text 만 출력하기


# TODO 5: 입력 토큰, 출력 토큰, stop_reason 출력하기


# 도전: max_tokens 를 50 으로 줄여서 실행해보고 stop_reason 이 어떻게 바뀌는지 확인
