import { BadRequestError } from './errors';

/** 경로 변수 → 양의 정수 (= @PathVariable Long id 의 타입 변환. 실패하면 400) */
export function parseId(value: string | string[] | undefined, name = 'id'): number {
  const n = Number(value);
  if (typeof value !== 'string' || !Number.isSafeInteger(n) || n <= 0) {
    throw new BadRequestError(`${name} 는 양의 정수여야 합니다: ${String(value)}`);
  }
  return n;
}
