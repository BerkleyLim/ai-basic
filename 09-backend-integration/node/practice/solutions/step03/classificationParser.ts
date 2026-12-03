/**
 * Step03 정답 (비교용 — 타입 검사·테스트 대상 아님).
 * src/step03/classificationParser.ts 에 그대로 복사해도 테스트가 통과한다.
 */
export const CATEGORIES = ['REFUND', 'DELIVERY', 'ACCOUNT', 'ORDER', 'PAYMENT', 'OTHER'] as const;
export type Category = (typeof CATEGORIES)[number];

export const URGENCIES = ['HIGH', 'NORMAL', 'LOW'] as const;
export type Urgency = (typeof URGENCIES)[number];

export interface Result {
  category: Category;
  urgency: Urgency;
  reason: string;
}

export class InvalidResultError extends Error {
  override name = 'InvalidResultError';
}

const KOREAN: [string, Category][] = [
  ['환불', 'REFUND'],
  ['반품', 'REFUND'],
  ['배송', 'DELIVERY'],
  ['계정', 'ACCOUNT'],
  ['로그인', 'ACCOUNT'],
  ['주문', 'ORDER'],
  ['결제', 'PAYMENT'],
];

export class ClassificationParser {
  parse(llmText: string | null | undefined): Result {
    // 1
    if (llmText == null || llmText.trim() === '') throw new InvalidResultError('분류 결과가 비어 있습니다.');

    // 2
    let root: unknown;
    try {
      root = JSON.parse(stripCodeFence(llmText));
    } catch {
      throw new InvalidResultError('분류 결과가 JSON 이 아닙니다.');
    }

    // 3
    const reason = text(root, 'reason');
    if (reason == null || reason.trim() === '') throw new InvalidResultError('분류 근거(reason)가 없습니다.');

    // 4
    return { category: category(text(root, 'category')), urgency: urgency(text(root, 'urgency')), reason: reason.trim() };
  }
}

export function stripCodeFence(text: string): string {
  const t = text.trim();
  if (t.startsWith('```')) {
    const firstNewline = t.indexOf('\n');
    const lastFence = t.lastIndexOf('```');
    if (firstNewline > 0 && lastFence > firstNewline) return t.slice(firstNewline + 1, lastFence).trim();
  }
  return t;
}

export function category(value: string | null): Category {
  if (value == null) return 'OTHER';
  const v = value.trim();
  const exact = CATEGORIES.find((c) => c === v.toUpperCase());
  if (exact) return exact;
  return KOREAN.find(([keyword]) => v.includes(keyword))?.[1] ?? 'OTHER';
}

export function urgency(value: string | null): Urgency {
  if (value == null) return 'NORMAL';
  switch (value.trim().toUpperCase()) {
    case 'HIGH':
    case '높음':
    case '긴급':
      return 'HIGH';
    case 'LOW':
    case '낮음':
      return 'LOW';
    default:
      return 'NORMAL';
  }
}

export function text(root: unknown, field: string): string | null {
  if (root == null || typeof root !== 'object' || Array.isArray(root)) return null;
  const value = (root as Record<string, unknown>)[field];
  return typeof value === 'string' ? value : null;
}
