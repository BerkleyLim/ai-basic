"""Step02 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. (Spring 연습장 SseChunkParserTest 와 같은 6개)"""

from step02.sse_chunk_parser import SseChunkParser

parser = SseChunkParser()


def test_글자_조각을_꺼낸다():
    chunk = parser.parse('data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}')
    assert chunk is not None
    assert chunk.content == "안녕"
    assert chunk.finish_reason is None
    assert chunk.done is False


def test_종료_사유를_꺼낸다():
    chunk = parser.parse('data: {"choices":[{"delta":{},"finish_reason":"length"}]}')
    assert chunk is not None
    assert chunk.finish_reason == "length"   # 잘림 → 서비스는 422 로 처리 (step01)
    assert chunk.content is None


def test_마지막_usage_줄에서_토큰_수를_꺼낸다():
    chunk = parser.parse('data: {"choices":[],"usage":{"prompt_tokens":173,"completion_tokens":347}}')
    assert chunk is not None
    assert chunk.prompt_tokens == 173
    assert chunk.completion_tokens == 347


def test_DONE_은_끝_표시():
    chunk = parser.parse("data: [DONE]")
    assert chunk is not None and chunk.done is True


def test_데이터가_아닌_줄은_무시한다():
    assert parser.parse("") is None
    assert parser.parse(": ping") is None
    assert parser.parse("event: message") is None
    assert parser.parse("data:   ") is None
    assert parser.parse(None) is None
    assert parser.parse('data: {"choices":[{"delta":{"content":"x"}}]}') is not None   # 다 None 만 돌려주면 통과 못 함


def test_조각들을_이어_붙이면_전체_문장():
    lines = [
        'data: {"choices":[{"delta":{"content":"환불은 "}}]}',
        "",
        'data: {"choices":[{"delta":{"content":"7일 이내"}}]}',
        'data: {"choices":[{"delta":{"content":"입니다."},"finish_reason":"stop"}]}',
        "data: [DONE]",
    ]
    text = ""
    for line in lines:
        chunk = parser.parse(line)
        if chunk is not None and chunk.content is not None:
            text += chunk.content
    assert text == "환불은 7일 이내입니다."
