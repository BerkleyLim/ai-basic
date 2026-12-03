"""Step02 정답: OpenAI 호환 스트리밍(SSE) 한 줄 해석기.

완성본: python/support-assistant/app/ai/sse_chunk_parser.py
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

    def parse(self, line: str | None) -> Chunk | None:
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
            c = (choices[0].get("delta") or {}).get("content")
            content = c if isinstance(c, str) else None
            f = choices[0].get("finish_reason")
            finish_reason = f if isinstance(f, str) else None
        prompt = completion = None
        usage = root.get("usage")
        if isinstance(usage, dict):
            prompt = int(usage.get("prompt_tokens") or 0)
            completion = int(usage.get("completion_tokens") or 0)
        return Chunk(content, finish_reason, prompt, completion)
