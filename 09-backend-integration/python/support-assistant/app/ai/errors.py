"""LLM 호출 예외 (step01b). 운영자가 "어디를 봐야 하는지" 로 나눈다."""


class LlmUnavailableError(Exception):
    """LLM 서버에 연결할 수 없음 (서버 다운, 네트워크, 타임아웃) → 503. 운영에서 가장 흔한 장애."""


class LlmServerError(Exception):
    """LLM 서버가 에러 응답 (모델 이름 틀림 404, 서버 내부 오류 500 등) → 502."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


# ---- step06: 임베딩 (문서 등록·검색). 같은 OpenAI 호환 서버라도 LLM 과 **따로** 나눈다 ----
# 운영자가 로그·응답의 stage 만 보고 "생성 모델이 죽었나, 임베딩 모델이 죽었나" 를 가를 수 있게 (DESIGN 5).


class EmbeddingError(Exception):
    """임베딩 단계 예외의 공통 부모 (응답에 stage="embedding" 을 붙이는 기준)."""


class EmbeddingUnavailableError(EmbeddingError):
    """임베딩 서버에 연결할 수 없음 (다운, 타임아웃) → 503. 검색도 같이 죽는다 (임베딩 장애 = 검색 장애)."""


class EmbeddingServerError(EmbeddingError):
    """임베딩 서버가 에러 응답 (모델 이름 틀림 404 등) 또는 응답 모양이 이상함 → 502."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class EmbeddingDimensionError(EmbeddingError):
    """응답 벡터 차원 ≠ 설정 dims (모델은 바꿨는데 테이블은 vector(1024)) → 500. 설정 사고라 재시도해도 안 낫는다."""
