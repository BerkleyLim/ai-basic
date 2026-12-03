"""연습장 공통 설정.

PRACTICE_SOLUTIONS=1 로 실행하면 내 TODO 파일 대신 solutions/ 의 정답으로 채점한다
(채점기 자체가 맞는지 확인용. 평소에는 쓰지 않는다):
    PRACTICE_SOLUTIONS=1 python -m pytest
"""

import os
import sys
from pathlib import Path

if os.getenv("PRACTICE_SOLUTIONS"):
    # import step02.xxx 가 solutions/step02 를 먼저 찾게 한다
    sys.path.insert(0, str(Path(__file__).parent / "solutions"))
