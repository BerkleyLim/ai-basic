"""자체 LLM 클라이언트 (step01b + step02 + step03, Spring 의 OpenAiCompatibleLlmClient).

Ollama, vLLM 은 둘 다 "OpenAI 호환 API" (POST {base_url}/chat/completions) 를 준다.
→ 이 클래스 하나로 개발(Ollama) / 운영(vLLM). base_url 만 바꾼다.

SDK(openai 패키지) 없이 httpx 로 직접 부른다 = Spring 이 RestClient 로 부른 것과 같은 이유
(필드 몇 개짜리 JSON API 일 뿐이고, 폐쇄망에서 라이브러리 반입이 적을수록 좋다).
"""

import logging
import time
from collections.abc import Generator
from typing import Any

import httpx

from app.ai.errors import LlmServerError, LlmUnavailableError
from app.ai.llm_client import FinishReason, LlmClient, LlmRequest, LlmResult
from app.ai.sse_chunk_parser import SseChunkParser
from app.common.config import Settings

log = logging.getLogger(__name__)

_FINISH = {"stop": FinishReason.STOP, "length": FinishReason.LENGTH, "content_filter": FinishReason.REFUSAL}


def to_finish_reason(value: str | None) -> FinishReason:
    return _FINISH.get(value or "", FinishReason.OTHER)


class OpenAiCompatibleLlmClient(LlmClient):

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        # transport: 테스트에서 httpx.MockTransport 를 끼우려고 (네트워크 없이 에러 처리 검증)
        self._settings = settings
        self._parser = SseChunkParser()
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
        # LLM 은 느리다 → 타임아웃을 나눈다. 연결은 짧게(서버가 죽었으면 빨리 503), 읽기는 길게(생성 대기).
        # 주의: httpx 의 read 타임아웃은 "바이트가 안 오는 시간" 기준이다.
        #   - 일반 호출: Ollama 는 다 만들 때까지 아무것도 안 보내므로 사실상 "생성 전체 대기 시간"
        #   - 스트리밍: "조각 사이 간격" (전체 시간 제한이 아님) — Spring HttpRequest.timeout 과 다르다
        timeout = httpx.Timeout(connect=5.0, read=settings.llm_timeout, write=10.0, pool=5.0)
        # Client 하나를 재사용 = 연결 재사용 (RestClient Bean 하나를 공유하는 것과 같다). 스레드 안전.
        self._http = httpx.Client(base_url=settings.llm_base_url, timeout=timeout, headers=headers,
                                  transport=transport)

    def close(self) -> None:
        self._http.close()

    # ---- step01b: 한 번에 ----

    def generate(self, request: LlmRequest) -> LlmResult:
        body: dict[str, Any] = {
            "model": self._settings.llm_model,
            "messages": self._messages(request),
            "max_tokens": self._settings.llm_max_tokens,
            "stream": False,
        }
        if request.json_schema is not None:
            body["response_format"] = self._response_format(request.json_schema)   # step03 (없으면 안 보냄)

        started = time.perf_counter()
        try:
            response = self._http.post("/chat/completions", json=body)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            # 4xx/5xx → 예: 모델 이름 틀림(404), 서버 오류(500)
            raise LlmServerError(e.response.status_code, e.response.text) from e
        except httpx.TransportError as e:
            # 연결 거부, 타임아웃 → 서버가 죽었거나 너무 느림 (ConnectError, ReadTimeout 모두 TransportError 하위)
            raise LlmUnavailableError(f"LLM 서버 연결 실패: {self._settings.llm_base_url} ({type(e).__name__})") from e

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise LlmServerError(502, "LLM 응답이 비어 있습니다.")
        choice = choices[0]
        usage = data.get("usage") or {}
        in_tokens, out_tokens = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)

        # 운영 관점: 요청마다 한 줄 (모델, 토큰, 지연) — 07 LLMOps 에서 지표로 발전
        log.info("llm provider=local model=%s in=%s out=%s finish=%s elapsedMs=%d",
                 data.get("model"), in_tokens, out_tokens, choice.get("finish_reason"),
                 (time.perf_counter() - started) * 1000)
        return LlmResult(
            text=(choice.get("message") or {}).get("content") or "",
            finish_reason=to_finish_reason(choice.get("finish_reason")),
            model=data.get("model") or self._settings.llm_model,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
        )

    # ---- step02: 진짜 스트리밍 ----

    def stream(self, request: LlmRequest) -> Generator[str, None, LlmResult]:
        """stream=true 로 요청하고 "data: {...}" 줄을 하나씩 읽어 조각을 yield. TTFT(첫 글자까지 시간)를 로그로."""
        body = {
            "model": self._settings.llm_model,
            "messages": self._messages(request),
            "max_tokens": self._settings.llm_max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},   # 마지막에 usage 줄을 받으려고
        }
        started = time.perf_counter()
        first_token_at: float | None = None
        text: list[str] = []
        finish: str | None = None
        in_tokens = out_tokens = 0
        try:
            # with 블록 = 응답 스트림을 반드시 닫는다. 바깥(클라이언트)이 끊겨 제너레이터가 닫혀도
            # 여기서 연결이 닫히고 → LLM 서버가 생성을 멈출 수 있다.
            with self._http.stream("POST", "/chat/completions", json=body) as response:
                if response.status_code >= 400:
                    raise LlmServerError(response.status_code, response.read().decode(errors="replace"))
                for line in response.iter_lines():          # JDK HttpClient ofLines() 자리
                    chunk = self._parser.parse(line)
                    if chunk is None:
                        continue
                    if chunk.content:
                        if first_token_at is None:
                            first_token_at = time.perf_counter()
                        text.append(chunk.content)
                        yield chunk.content
                    if chunk.finish_reason is not None:
                        finish = chunk.finish_reason
                    if chunk.prompt_tokens is not None:
                        in_tokens = chunk.prompt_tokens
                    if chunk.completion_tokens is not None:
                        out_tokens = chunk.completion_tokens
        except httpx.TransportError as e:
            raise LlmUnavailableError(f"LLM 서버 연결 실패: {self._settings.llm_base_url} ({type(e).__name__})") from e

        ttft = -1 if first_token_at is None else (first_token_at - started) * 1000
        log.info("llm provider=local stream=true model=%s in=%s out=%s finish=%s ttftMs=%d elapsedMs=%d",
                 self._settings.llm_model, in_tokens, out_tokens, finish, ttft,
                 (time.perf_counter() - started) * 1000)
        return LlmResult("".join(text), to_finish_reason(finish), self._settings.llm_model, in_tokens, out_tokens)

    # ---- 공통 ----

    @staticmethod
    def _messages(request: LlmRequest) -> list[dict[str, str]]:
        return [{"role": "system", "content": request.system},
                {"role": "user", "content": request.user_message}]

    @staticmethod
    def _response_format(schema: dict[str, Any]) -> dict[str, Any]:
        """step03: 구조화 출력. Ollama/vLLM 은 이 스키마로 **생성 자체를 제한**한다. 그래도 백엔드는 다시 검증한다."""
        return {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": schema}}
