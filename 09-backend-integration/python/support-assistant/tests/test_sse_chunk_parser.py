"""step02: 스트리밍 한 줄 해석. 네트워크·LLM 없이 문자열만으로 검증한다 (Spring SseChunkParserTest 와 같은 내용).

실행: python -m pytest tests/test_sse_chunk_parser.py
"""

from app.ai.sse_chunk_parser import SseChunkParser

parser = SseChunkParser()


def test_글자_조각을_꺼낸다():
    chunk = parser.parse('data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}')
    assert chunk.content == "안녕"
    assert chunk.finish_reason is None
    assert chunk.done is False


def test_종료_사유와_토큰_수를_꺼낸다():
    assert parser.parse('data: {"choices":[{"delta":{},"finish_reason":"stop"}]}').finish_reason == "stop"
    usage = parser.parse('data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}')
    assert usage.prompt_tokens == 120
    assert usage.completion_tokens == 40
    assert usage.content is None


def test_DONE_은_끝_표시():
    assert parser.parse("data: [DONE]").done is True


def test_데이터가_아닌_줄은_무시한다():
    assert parser.parse("") is None
    assert parser.parse(": ping") is None
    assert parser.parse("event: message") is None
    assert parser.parse(None) is None
