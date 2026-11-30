"""실습 2: 스트리밍

할 일: 일반 호출을 스트리밍으로 바꾼다.
막히면: ../02_stream.py 참고
실행: uv run python 01-llm-api/practice/ex02_stream.py
"""

import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from common import DEFAULTS, client

QUESTION = "HTTP/1.1, HTTP/2, HTTP/3 차이를 자세히 설명해줘."

start = time.time()
first_token_at = None

# TODO 1: client.beta.messages.stream(...) 을 with 문으로 열기
#   - **DEFAULTS, max_tokens=64000, messages=[...] 전달
# TODO 2: stream.text_stream 을 돌면서 print(text, end="", flush=True)
# TODO 3: 첫 조각이 도착한 시간을 first_token_at 에 기록
#   (if first_token_at is None: first_token_at = time.time())


total = time.time() - start
# TODO 4: "첫 글자까지 걸린 시간" 과 "전체 시간" 출력
#   → 스트리밍이 왜 체감 속도를 높이는지 숫자로 확인
