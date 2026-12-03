"""Step02 실습: OpenAI 호환 스트리밍(SSE) 한 줄 해석기

무엇을 배우나: 스트리밍 응답이 "data: {...}" 줄로 온다는 것, 그 한 줄을 안전하게 꺼내는 법 (json, dict.get, isinstance)

스트리밍으로 LLM 을 부르면 응답이 줄 단위로 흘러온다:
    data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
    data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
    data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}
    data: [DONE]

할 일: TODO 를 채워서 tests/test_step02_sse_chunk_parser.py 를 전부 초록으로.
실행 (practice 폴더에서):  python -m pytest tests/test_step02_sse_chunk_parser.py
막히면: solutions/step02/sse_chunk_parser.py
완성본이 실제로 쓰는 곳: python/support-assistant/app/ai/openai_compatible.py 의 stream()
"""

import json  # noqa: F401  (TODO 4 에서 사용)
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    """한 줄 해석 결과. done=True 면 스트림 끝([DONE])."""
    content: str | None = None
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    done: bool = False


class SseChunkParser:

    def parse(self, line: str | None) -> Chunk | None:
        # TODO 1: line 이 None 이거나 "data:" 로 시작하지 않으면 None (빈 줄, ": ping", "event: ..." 는 무시)

        # TODO 2: "data:" 뒤를 잘라 strip() → data. 비어 있으면 None

        # TODO 3: data 가 "[DONE]" 이면 Chunk(done=True)

        # TODO 4: JSON 해석  root = json.loads(data)
        #   choices = root.get("choices") or []  → 비어 있지 않으면 choices[0]
        #   content       = choices[0]["delta"]["content"]   → 문자열이면 그대로, 아니면 None
        #   finish_reason = choices[0]["finish_reason"]      → 문자열이면 그대로, 아니면 None (null 은 None)
        #   root["usage"] 가 dict 면 prompt_tokens / completion_tokens 를 int 로
        #   힌트: KeyError 를 피하려면 dict.get(), 타입 확인은 isinstance(x, str) / isinstance(x, dict)

        return None
