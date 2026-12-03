/**
 * Step08 실습: 출력 가드레일 checkOutput (6규칙)
 *
 * 배경: LLM 초안은 그대로 고객에게 나가면 안 되는 말을 가끔 쓴다. 지금까지 실제로 나온 사고:
 *   - password_request : "비밀번호를 알려주시면" (보안 사고)
 *   - claimed_action   : "전송하였습니다" (초안은 아무것도 실행하지 않는데 했다고 씀)
 *   - foreign_script   : 중국어·러시아어 섞임 ("잠болезн니다")
 *   - internal_leak    : 내부 보상 금액 "5,000원" 이 고객용 초안에
 *   - invented_contact : 근거 문서에 없는 연락처 "010-XXXX-XXXX", 지어낸 링크
 *   - placeholder      : "[회사명]", "[주문취소 페이지 링크]" 같은 자리표시자
 * 규칙에 걸려도 **막거나 고치지 않는다** → needsReview 로 상담원이 검토 (자동 발송 금지).
 *
 * 할 일: TODO 를 채워서 test/step08/outputGuard.test.ts 를 전부 초록으로.
 *   npx vitest run test/step08
 * 막히면: solutions/step08/outputGuard.ts,
 *        완성본: node/support-assistant/src/assistant/guard/guardrails.ts, 원본: 06-eval-guardrail/guardrails.py
 */

export interface Violation {
  rule: string;
  evidence: string;
}

// ── 06 에서 그대로 가져온 정규식 (고치지 않는다) ──
/** "알려 주세요/주시면" (요구) 만. "알려드릴 수 없습니다" (거절) 는 정상 */
export const PASSWORD_REQUEST = /(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)/;
export const CLAIMED_ACTION = /(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다/;
/** 한자 · 가나 · 키릴 · 태국 · 아랍 문자 (g: 전부 찾기) */
export const FOREIGN_SCRIPT = /[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]/gu;

/** maskPii 가 넣는 태그. 이건 자리표시자 위반이 아니다 */
export const MASK_TAGS = ['[주민번호]', '[카드번호]', '[전화번호]', '[이메일]'];

// ── step08 에서 새로 만드는 정규식 ──
/**
 * TODO 1: 연락처 꼴 4개 (전부 g 플래그)
 *   - 전화번호: 0 + 숫자 1~2개, (- 나 공백 선택) 숫자 3~4개, (- 나 공백 선택) 숫자 4개   예) 02-123-4567, 010 1234 5678
 *   - X 로 가린 번호: 0 + 숫자 1~2개 - X 3~4개 - X 4개                                    예) 010-XXXX-XXXX
 *   - URL: http:// 또는 https:// 뒤로 공백 아닌 글자들
 *   - 이메일: \b[\w.+-]+@[\w-]+\.[\w.]+\b  (06 PII 이메일 정규식)
 */
export const CONTACT_PATTERNS: RegExp[] = [];

/** TODO 2: 대괄호 안 1~30자 (] 와 줄바꿈은 안 됨) 예) [회사명]  (g 플래그) */
export const PLACEHOLDER = /(?!)/g;

/** 텍스트의 연락처 꼴 문자열 전부 (중복 제거, CONTACT_PATTERNS 순서 → 나온 순서). 근거 문서에 돌리면 allowedContacts */
export function findContacts(text: string): string[] {
  // TODO 3: 패턴마다 text.match(p) (g 정규식 → 전부, 없으면 null) 를 모아 중복 제거
  void text;
  throw new Error('TODO');
}

/**
 * 초안 검사. 규칙 순서대로 Violation 을 모은다 (빈 배열 = 통과).
 *   1) password_request : 처음 걸린 부분 1개 (evidence = 걸린 글자 그대로)
 *   2) claimed_action   : 처음 걸린 부분 1개
 *   3) foreign_script   : 외국 문자 **앞 10개를 이어 붙여** 1개
 *   4) internal_leak    : leakMarkers 중 초안에 든 것마다 1개 (leakMarkers 순서)
 *   5) invented_contact : 초안의 연락처(findContacts) 중 allowedContacts 에 없는 것마다 1개
 *   6) placeholder      : [..] 중 MASK_TAGS 가 아닌 것마다 1개 (같은 것은 한 번만)
 *
 * 힌트: g 없는 정규식은 .exec(text) → 배열|null, [0] 이 걸린 글자. g 정규식은 text.match(re) → 전부 | null.
 *       g 정규식에 .test()/.exec() 를 쓰면 lastIndex 상태 때문에 두 번째 호출 결과가 달라진다 → match 를 쓰자.
 */
export function checkOutput(text: string, leakMarkers: string[] = [], allowedContacts: string[] = []): Violation[] {
  // TODO 4: 위 6규칙
  void text;
  void leakMarkers;
  void allowedContacts;
  throw new Error('TODO');
}
