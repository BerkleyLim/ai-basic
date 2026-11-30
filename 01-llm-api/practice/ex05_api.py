"""실습 5: FastAPI 엔드포인트 만들기

할 일: 문의 분류 API 를 만든다. (실습 3 + FastAPI)
막히면: ../app.py 참고
실행: uv run uvicorn ex05_api:app --app-dir 01-llm-api/practice --reload
테스트: http://localhost:8000/docs
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI
from pydantic import BaseModel

from common import DEFAULTS, async_client

app = FastAPI(title="practice-05")


class ClassifyRequest(BaseModel):
    ticket: str


# TODO 1: 응답 DTO (실습 3의 TicketClassification 재사용 또는 새로 정의)
class ClassifyResponse(BaseModel):
    pass


# TODO 2: POST /tickets/classify 엔드포인트
#   - async def 로 만들고 await async_client.beta.messages.parse(...) 호출
#   - output_format=ClassifyResponse
#   - response.parsed_output 반환


# 도전 1: stop_reason 이 "refusal" 이면 422 에러 반환
# 도전 2: 응답에 input_tokens / output_tokens 도 같이 반환 (비용 추적)
