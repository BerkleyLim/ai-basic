/**
 * Step03 실습: LLM 이 돌려준 분류 JSON 을 검증된 결과로 바꾸기
 *
 * 작은 자체 LLM 은 JSON 스키마를 줘도 이런 걸 섞어 보낸다 (그래서 백엔드가 다시 검증한다):
 *   ```json ... ```  코드 블록 / "refund" 소문자 / "배송 문의" 한국어 / 목록에 없는 값 / reason 누락 / JSON 아님
 *
 * 할 일: TODO 를 채워서 test/step03/classificationParser.test.ts 를 전부 초록으로.
 *   npx vitest run test/step03
 * 막히면: solutions/step03/classificationParser.ts,
 *        완성본: node/support-assistant/src/assistant/classify/classificationParser.ts
 */

/** Java enum 대신: 값 배열(as const) + 그 값들의 유니온 타입 */
export const CATEGORIES = ['REFUND', 'DELIVERY', 'ACCOUNT', 'ORDER', 'PAYMENT', 'OTHER'] as const;
export type Category = (typeof CATEGORIES)[number];

export const URGENCIES = ['HIGH', 'NORMAL', 'LOW'] as const;
export type Urgency = (typeof URGENCIES)[number];

export interface Result {
  category: Category;
  urgency: Urgency;
  reason: string;
}

/** 검증 실패 → 완성본에서는 422 (AiResponseError) */
export class InvalidResultError extends Error {
  override name = 'InvalidResultError';
}

export class ClassificationParser {
  parse(llmText: string | null | undefined): Result {
    // TODO 1: null/undefined 이거나 공백뿐이면 InvalidResultError

    // TODO 2: stripCodeFence 로 코드 블록 벗기고 JSON.parse(...)
    //         SyntaxError 가 나면 InvalidResultError("JSON 아님")  (try { ... } catch { ... })

    // TODO 3: reason 이 없거나 공백이면 InvalidResultError  (아래 text(root, 'reason') 사용)

    // TODO 4: { category: category(...), urgency: urgency(...), reason: reason.trim() }
    void llmText;
    throw new Error('TODO');
  }
}

/** ```json\n{...}\n``` → {...}. 코드 블록이 아니면 그대로(trim). */
export function stripCodeFence(text: string): string {
  // TODO 5: "```" 로 시작하면 첫 줄바꿈 다음부터 마지막 "```" 앞까지 (indexOf, lastIndexOf, slice)
  return text.trim();
}

/** 대소문자 무시하고 값 이름으로. 안 되면 한국어 키워드(환불·반품→REFUND, 배송→DELIVERY, 계정·로그인→ACCOUNT,
 *  주문→ORDER, 결제→PAYMENT). 그래도 아니면 OTHER. null 도 OTHER. */
export function category(value: string | null): Category {
  // TODO 6  힌트: CATEGORIES.find(c => c === value.trim().toUpperCase()), value.includes('환불')
  void value;
  return 'OTHER';
}

/** HIGH/높음/긴급 → HIGH, LOW/낮음 → LOW, 그 외·null → NORMAL */
export function urgency(value: string | null): Urgency {
  // TODO 7
  void value;
  return 'NORMAL';
}

/** JSON 객체의 문자열 필드만 꺼낸다 (숫자·null·배열이면 null). 그대로 쓰면 된다. */
export function text(root: unknown, field: string): string | null {
  if (root == null || typeof root !== 'object' || Array.isArray(root)) return null;
  const value = (root as Record<string, unknown>)[field];
  return typeof value === 'string' ? value : null;
}
