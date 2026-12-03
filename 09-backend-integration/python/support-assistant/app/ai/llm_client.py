"""LLM 호출 인터페이스 (step01b, Spring 의 LlmClient).

AssistantService 는 이 추상 클래스만 안다. 실제 구현은 설정이 고른다 (지금은 자체 LLM 하나).
JDBC 인터페이스와 같다: 드라이버(구현체)만 바꾸면 Ollama ↔ vLLM ↔ (비교용) Claude.
"""

from abc import ABC, abstractmethod
from collections.abc import Generator
from dataclasses import dataclass
from enum import Enum
from typing import Any


class FinishReason(Enum):
    """왜 끝났나. 제공자마다 이름이 달라서 공통으로 맞춘다.
    OpenAI 호환 finish_reason: stop / length / content_filter, Anthropic stop_reason: end_turn / max_tokens / refusal"""
    STOP = "STOP"        # 정상 종료
    LENGTH = "LENGTH"    # 길이 제한으로 잘림
    REFUSAL = "REFUSAL"  # 거절 / 콘텐츠 필터
    OTHER = "OTHER"


@dataclass(frozen=True)
class LlmRequest:
    """system 프롬프트 + 사용자 메시지 (+ 선택: 응답 JSON 스키마, step03)."""
    system: str
    user_message: str
    json_schema: dict[str, Any] | None = None   # 있으면 response_format=json_schema 로 보낸다


@dataclass(frozen=True)
class LlmResult:
    """제공자와 무관한 공통 응답."""
    text: str
    finish_reason: FinishReason
    model: str
    input_tokens: int
    output_tokens: int


class LlmClient(ABC):

    @abstractmethod
    def generate(self, request: LlmRequest) -> LlmResult:
        ...

    def stream(self, request: LlmRequest) -> Generator[str, None, LlmResult]:
        """스트리밍 생성 (step02). 글자 조각을 yield 하고, 끝나면 전체 결과를 **return** 한다.

        Spring 은 `stream(request, Consumer<String> onToken)` 콜백이었다. Python 은 제너레이터가 더 자연스럽다:
            result = yield from llm.stream(req)    # 조각은 바깥으로 흘려보내고, return 값은 result 로 받는다

        기본 구현 = "한 번에 생성해서 한 조각" (Spring 의 default 메서드와 같다).
        스트리밍을 못 하는 구현체도 같은 인터페이스로 쓸 수 있고, 자체 LLM 구현체는 진짜 스트리밍으로 덮어쓴다.
        """
        result = self.generate(request)
        yield result.text
        return result

    def close(self) -> None:
        """앱 종료 때 자원 정리 (HTTP 연결 등). 정리할 게 없으면 그대로."""
