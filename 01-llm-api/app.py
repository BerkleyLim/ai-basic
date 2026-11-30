"""5. FastAPI 연동: 일반 응답 / 스트리밍 응답 엔드포인트.

개념
- FastAPI = Python 의 Spring Boot (REST API 프레임워크), uvicorn = 내장 Tomcat
- async def + await : 비동기. LLM 응답을 기다리는 동안 다른 요청을 처리할 수 있다.
  (LLM 은 수 초~수십 초 걸려서 동기로 막으면 서버가 금방 포화된다)
- StreamingResponse : 응답을 조금씩 흘려보내기 (Spring 의 SseEmitter / Flux 같은 것)

실행: uv run uvicorn app:app --app-dir 01-llm-api --reload
문서: http://localhost:8000/docs (Swagger UI 자동 생성)
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from common import DEFAULTS, async_client

app = FastAPI(title="01-llm-api")


# 요청/응답 DTO. FastAPI 가 JSON ↔ 객체 변환 + 검증 (= @RequestBody + @Valid)
class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    answer: str
    input_tokens: int
    output_tokens: int


# @app.post = @PostMapping
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    response = await async_client.beta.messages.create(
        **DEFAULTS,
        max_tokens=16000,
        messages=[{"role": "user", "content": req.message}],
    )
    if response.stop_reason == "refusal":
        raise HTTPException(status_code=422, detail="요청이 거절되었습니다.")

    answer = "".join(b.text for b in response.content if b.type == "text")
    return ChatResponse(
        answer=answer,
        input_tokens=response.usage.input_tokens,   # 비용 추적을 위해 같이 반환
        output_tokens=response.usage.output_tokens,
    )


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    # 제너레이터: yield 할 때마다 그 조각이 클라이언트로 바로 전송된다
    async def generate():
        async with async_client.beta.messages.stream(
            **DEFAULTS,
            max_tokens=64000,
            messages=[{"role": "user", "content": req.message}],
        ) as stream:
            async for text in stream.text_stream:
                yield text

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")
