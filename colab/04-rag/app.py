"""
RAG API — POST /assistant/ask  →  답변 초안 + 출처 (노트의 SupportAssistantService 를 HTTP 로)

배우는 것
- 03_rag_answer.py 의 answer() 를 그대로 API 로 감싼다. (Controller → Service → Repository)
- 응답에 출처(sources) 와 LLM 호출 여부, 걸린 시간을 같이 준다 → 화면에서 출처 표시, 운영에서 지표로.
- ⚠️ roles 를 요청 바디로 받는 건 **실습용**이다. 실제로는 로그인 정보(Spring Security 의 권한)에서 꺼낸다.
  사용자가 보낸 값으로 권한을 정하면 아무나 admin 문서를 본다.

실행: uvicorn app:app --app-dir 04-rag --port 8001
호출:
  curl -s localhost:8001/assistant/ask -H 'Content-Type: application/json' \
    -d '{"question":"불량이면 반품 사유 코드는 뭘로 해요?"}' | python3 -m json.tool --no-ensure-ascii
"""

import importlib

import psycopg
from fastapi import FastAPI
from pydantic import BaseModel, Field

from common import DATABASE_URL

rag = importlib.import_module("03_rag_answer")  # 파일 이름이 숫자로 시작해서 import 문을 못 쓴다

app = FastAPI(title="RAG 답변 초안 API (실습)")


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    roles: list[str] = ["agent"]  # 실습용. 실제로는 인증 정보에서


class AskResponse(BaseModel):
    answer: str
    sources: list[str]
    used_llm: bool
    elapsed_sec: float


@app.post("/assistant/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    # 요청마다 연결 (실습용 단순 구성. 운영은 커넥션 풀 = HikariCP 같은 것)
    with psycopg.connect(DATABASE_URL) as conn:
        a = rag.answer(conn, req.question, req.roles)
    return AskResponse(answer=a.text, sources=a.sources, used_llm=a.used_llm, elapsed_sec=round(a.elapsed, 1))
