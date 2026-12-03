"""step01b/02/03: 자체 LLM 클라이언트의 요청 모양과 에러 변환. 진짜 Ollama 대신 httpx.MockTransport 를 끼운다
(Spring 의 MockRestServiceServer 자리).

실행: python -m pytest tests/test_openai_compatible.py
"""

import json

import httpx
import pytest

from app.ai.errors import LlmServerError, LlmUnavailableError
from app.ai.llm_client import FinishReason, LlmRequest
from app.ai.openai_compatible import OpenAiCompatibleLlmClient
from app.common.config import Settings

SETTINGS = Settings(database_url="unused", llm_base_url="http://llm.test/v1", llm_api_key="",
                    llm_model="test-model", llm_max_tokens=64, llm_timeout=5)


def client(handler) -> OpenAiCompatibleLlmClient:
    return OpenAiCompatibleLlmClient(SETTINGS, transport=httpx.MockTransport(handler))


def test_정상_응답과_스키마_전송():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={
            "model": "test-model",
            "choices": [{"message": {"content": "{}"}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 64}})

    result = client(handler).generate(LlmRequest("sys", "user", json_schema={"type": "object"}))
    assert result.finish_reason == FinishReason.LENGTH          # 잘림 → 서비스가 422 로
    assert (result.input_tokens, result.output_tokens) == (10, 64)
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["schema"] == {"type": "object"}
    assert sent["stream"] is False


def test_스키마가_없으면_response_format_을_안_보낸다():
    def handler(request):
        assert "response_format" not in json.loads(request.content)
        return httpx.Response(200, json={"model": "m", "choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]})

    assert client(handler).generate(LlmRequest("s", "u")).text == "hi"


def test_서버_다운은_LlmUnavailable():
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(LlmUnavailableError):
        client(handler).generate(LlmRequest("s", "u"))


def test_서버_에러_응답은_LlmServerError():
    def handler(request):
        return httpx.Response(404, json={"error": "model not found"})

    with pytest.raises(LlmServerError) as e:
        client(handler).generate(LlmRequest("s", "u"))
    assert e.value.status_code == 404


def test_스트리밍은_조각을_내보내고_결과를_return():
    lines = [
        'data: {"choices":[{"delta":{"content":"환불은 "}}]}',
        ": ping",
        'data: {"choices":[{"delta":{"content":"가능합니다."},"finish_reason":"stop"}]}',
        'data: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":3}}',
        "data: [DONE]",
    ]

    def handler(request):
        assert json.loads(request.content)["stream_options"] == {"include_usage": True}
        return httpx.Response(200, content="\n\n".join(lines).encode())

    gen = client(handler).stream(LlmRequest("s", "u"))
    tokens = []
    while True:
        try:
            tokens.append(next(gen))
        except StopIteration as stop:
            result = stop.value
            break
    assert tokens == ["환불은 ", "가능합니다."]
    assert result.text == "환불은 가능합니다."
    assert result.finish_reason == FinishReason.STOP
    assert (result.input_tokens, result.output_tokens) == (5, 3)
