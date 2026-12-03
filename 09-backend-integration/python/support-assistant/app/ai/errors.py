"""LLM 호출 예외 (step01b). 운영자가 "어디를 봐야 하는지" 로 나눈다."""


class LlmUnavailableError(Exception):
    """LLM 서버에 연결할 수 없음 (서버 다운, 네트워크, 타임아웃) → 503. 운영에서 가장 흔한 장애."""


class LlmServerError(Exception):
    """LLM 서버가 에러 응답 (모델 이름 틀림 404, 서버 내부 오류 500 등) → 502."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
