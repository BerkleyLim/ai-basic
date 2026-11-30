"""실습 3: 구조화 출력

할 일: 고객 문의를 분류하는 DTO 를 만들고 LLM 결과를 그 형식으로 받는다.
막히면: ../03_structured.py 참고
실행: uv run python 01-llm-api/practice/ex03_structured.py
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel

from common import DEFAULTS, client

tickets = [
    "주문한 지 10일 됐는데 아직도 안 왔어요. 환불해주세요.",
    "비밀번호를 바꿨는데 로그인이 안 됩니다.",
    "다음 달에 단체 주문 하려는데 할인 되나요?",
]


# TODO 1: 문의 분류 DTO 만들기
#   필드 예시: category (배송/환불/계정/영업/기타), urgency (low/medium/high),
#             summary (한 줄 요약), needs_human (상담원 연결 필요 여부: bool)
class TicketClassification(BaseModel):
    pass


for ticket in tickets:
    # TODO 2: client.beta.messages.parse(...) 로 호출하고 output_format 에 DTO 지정
    # TODO 3: response.parsed_output 의 각 필드 출력
    pass

# 도전: 결과를 리스트에 모아서 category 별 개수 집계해보기 (실서비스의 통계 대시보드처럼)
