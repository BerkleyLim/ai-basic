import { AiResponseError } from '../../common/errors';
import { TICKET_CATEGORIES, type TicketCategory, type Urgency } from './classification';

/**
 * LLM 이 돌려준 분류 JSON → 검증된 결과 (step03, = Java 의 ClassificationParser).
 *
 * JSON 스키마로 생성을 제한해도 **백엔드는 다시 검증**한다 (스키마 미지원 서빙 엔진, 모델 교체 등).
 * 작은 자체 LLM 이 실제로 자주 하는 것들을 받아 준다:
 *   - ```json ... ``` 코드 블록으로 감싸기          → 벗겨서 해석
 *   - "refund", "환불" 처럼 대소문자·한국어로 쓰기    → 값 매핑
 *   - 목록에 없는 카테고리                          → OTHER (분류 실패로 막지 않는다)
 *   - JSON 자체가 깨짐, reason 없음                 → AiResponseError (422)
 *
 * 네트워크·LLM 없이 문자열만 다루는 순수 함수 → 단위 테스트 (node/practice step03 의 실습 대상).
 */
export interface ParsedClassification {
  category: TicketCategory;
  urgency: Urgency;
  reason: string;
}

/** 순서대로 검사 (처음 맞는 것) */
const KOREAN: [string, TicketCategory][] = [
  ['환불', 'REFUND'],
  ['반품', 'REFUND'],
  ['배송', 'DELIVERY'],
  ['계정', 'ACCOUNT'],
  ['로그인', 'ACCOUNT'],
  ['주문', 'ORDER'],
  ['결제', 'PAYMENT'],
];

export class ClassificationParser {
  parse(llmText: string | null | undefined): ParsedClassification {
    if (llmText == null || llmText.trim() === '') {
      throw new AiResponseError('분류 결과가 비어 있습니다.');
    }
    let root: unknown;
    try {
      root = JSON.parse(stripCodeFence(llmText));
    } catch {
      throw new AiResponseError('분류 결과가 JSON 이 아닙니다.');
    }
    const reason = text(root, 'reason');
    if (reason == null || reason.trim() === '') {
      throw new AiResponseError('분류 근거(reason)가 없습니다.');
    }
    return { category: category(text(root, 'category')), urgency: urgency(text(root, 'urgency')), reason: reason.trim() };
  }
}

/** ```json\n{...}\n``` → {...}. 코드 블록이 아니면 그대로(trim). */
export function stripCodeFence(text: string): string {
  const t = text.trim();
  if (t.startsWith('```')) {
    const firstNewline = t.indexOf('\n');
    const lastFence = t.lastIndexOf('```');
    if (firstNewline > 0 && lastFence > firstNewline) {
      return t.slice(firstNewline + 1, lastFence).trim();
    }
  }
  return t;
}

/** 대소문자 무시하고 값 이름으로. 안 되면 한국어 키워드. 그래도 아니면 OTHER. */
export function category(value: string | null): TicketCategory {
  if (value == null) return 'OTHER';
  const v = value.trim();
  const upper = v.toUpperCase();
  const exact = TICKET_CATEGORIES.find((c) => c === upper);
  if (exact) return exact;
  return KOREAN.find(([keyword]) => v.includes(keyword))?.[1] ?? 'OTHER';
}

/** HIGH/높음/긴급 → HIGH, LOW/낮음 → LOW, 그 외·null → NORMAL */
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

/** JSON 객체의 문자열 필드만 꺼낸다 (숫자·null·배열이면 null). JSON.parse('123') 같은 객체 아닌 값도 안전하게. */
function text(root: unknown, field: string): string | null {
  if (root == null || typeof root !== 'object' || Array.isArray(root)) return null;
  const value = (root as Record<string, unknown>)[field];
  return typeof value === 'string' ? value : null;
}
