/**
 * LLM 서버에 연결할 수 없음 (서버 다운, 네트워크, 타임아웃) → 503.
 * 운영에서 가장 흔한 장애. 알림 대상. (= LlmUnavailableException)
 */
export class LlmUnavailableError extends Error {
  override name = 'LlmUnavailableError';
}

/** LLM 서버가 에러 응답을 줌 (모델 이름 틀림 404, 서버 내부 오류 500 등) → 502. (= LlmServerException) */
export class LlmServerError extends Error {
  override name = 'LlmServerError';
  constructor(
    readonly statusCode: number,
    message: string,
  ) {
    super(message);
  }
}

/** 클라이언트(상담원 화면)가 먼저 연결을 끊어서 LLM 호출을 취소함. 응답할 곳이 없으니 로그만 남긴다. */
export class LlmCancelledError extends Error {
  override name = 'LlmCancelledError';
}

/**
 * step06: 임베딩 서버에 연결할 수 없음 (서버 다운, 주소 틀림, 시간 초과) → 503 + stage "embedding".
 * 임베딩 장애 = 문서 등록 장애 (step07 부터는 검색 장애). (= EmbeddingUnavailableException)
 */
export class EmbeddingUnavailableError extends Error {
  override name = 'EmbeddingUnavailableError';
}

/**
 * step06: 임베딩 서버가 에러 응답(모델 이름 틀림 404 등) 또는 쓸 수 없는 응답
 * (개수가 다름, **차원이 설정과 다름**) → 502 + stage "embedding".
 * 차원 불일치 = 모델을 바꿨는데 테이블은 vector(1024) 인 사고. DB 에 넣기 전에 여기서 멈춘다.
 */
export class EmbeddingServerError extends Error {
  override name = 'EmbeddingServerError';
  constructor(
    readonly statusCode: number,
    message: string,
  ) {
    super(message);
  }
}

/** step06: 응답 벡터 차원 ≠ 설정 dims (예: 모델을 768차원짜리로 바꿈). 502 로 응답하고, 로그에 두 숫자를 남긴다. */
export class EmbeddingDimensionError extends EmbeddingServerError {
  override name = 'EmbeddingDimensionError';
  constructor(
    readonly expected: number,
    readonly actual: number,
    model: string,
  ) {
    super(502, `임베딩 차원 불일치: 설정 ${expected}, 응답 ${actual} (model=${model}). 모델을 바꿨다면 EMBEDDING_DIMS 와 테이블 vector(N) 도 같이 바꾸고 문서를 재등록해야 합니다.`);
  }
}
