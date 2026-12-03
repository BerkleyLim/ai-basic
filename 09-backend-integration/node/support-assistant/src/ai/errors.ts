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
