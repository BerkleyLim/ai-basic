/** 404 (= Spring 의 NotFoundException) */
export class NotFoundError extends Error {
  override name = 'NotFoundError';
}

/** 400: 경로 변수 형식 오류 등 (본문 검증 실패는 ZodError 로 따로 온다) */
export class BadRequestError extends Error {
  override name = 'BadRequestError';
}

/** 422: AI 응답을 쓸 수 없음 (거절, 길이 제한으로 잘림, 분류 JSON 깨짐) (= AiResponseException) */
export class AiResponseError extends Error {
  override name = 'AiResponseError';
}
