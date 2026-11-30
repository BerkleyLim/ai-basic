"""4. FastAPI 연동: 일반 응답 / 스트리밍 응답 엔드포인트.

실행: uv run uvicorn app:app --app-dir 01-llm-api --reload
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from common import DEFAULTS, async_client

app = FastAPI(title="01-llm-api")


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    answer: str
    input_tokens: int
    output_tokens: int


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
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    async def generate():
        async with async_client.beta.messages.stream(
            **DEFAULTS,
            max_tokens=64000,
            messages=[{"role": "user", "content": req.message}],
        ) as stream:
            async for text in stream.text_stream:
                yield text

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")
