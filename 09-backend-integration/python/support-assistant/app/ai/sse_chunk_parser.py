"""OpenAI 호환 스트리밍 응답(SSE) 한 줄 해석 (step02, Spring 의 SseChunkParser 와 같은 동작).

stream=true 로 부르면 응답이 줄 단위로 흘러온다:
    data: {"choices":[{"delta":{"content":"안녕"},"finish_reason":null}]}
    data: {"choices":[{"delta":{},"finish_reason":"stop"}]}
    data: {"choices":[],"usage":{"prompt_tokens":120,"completion_tokens":40}}   ← stream_options.include_usage
    data: [DONE]
빈 줄, "data:" 가 아닌 줄(주석 ": ping", "event: ..." 등)은 무시(None).

네트워크 없이 문자열만 다루는 순수 함수 → 단위 테스트 쉬움 (python/practice step02 실습 대상).
"""

import json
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

    def parse(self, line: str | None) -> Chunk | None:   # Optional<Chunk> 자리 → None
        if line is None or not line.startswith("data:"):
            return None
        data = line[len("data:"):].strip()
        if not data:
            return None
        if data == "[DONE]":
            return Chunk(done=True)

        root = json.loads(data)
        content = finish_reason = None
        choices = root.get("choices") or []
        if choices:
            choice = choices[0]
            c = (choice.get("delta") or {}).get("content")
            content = c if isinstance(c, str) else None
            f = choice.get("finish_reason")
            finish_reason = f if isinstance(f, str) else None
        prompt = completion = None
        usage = root.get("usage")
        if isinstance(usage, dict):
            prompt = int(usage.get("prompt_tokens") or 0)
            completion = int(usage.get("completion_tokens") or 0)
        return Chunk(content, finish_reason, prompt, completion)
