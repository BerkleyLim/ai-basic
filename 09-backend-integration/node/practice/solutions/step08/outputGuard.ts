/**
 * Step08 정답: 출력 가드레일 checkOutput (완성본 node/support-assistant/src/assistant/guard/guardrails.ts 와 같다).
 * src/step08/outputGuard.ts 에 통째로 복사해도 테스트가 통과한다.
 */

export interface Violation {
  rule: string;
  evidence: string;
}

export const PASSWORD_REQUEST = /(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)/;
export const CLAIMED_ACTION = /(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다/;
export const FOREIGN_SCRIPT = /[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]/gu;

export const MASK_TAGS = ['[주민번호]', '[카드번호]', '[전화번호]', '[이메일]'];

export const CONTACT_PATTERNS: RegExp[] = [
  /0\d{1,2}[- ]?\d{3,4}[- ]?\d{4}/g, // 전화번호
  /0\d{1,2}-X{3,4}-X{4}/g, // X 로 가린 가짜 번호
  /https?:\/\/\S+/g, // URL
  /\b[\w.+-]+@[\w-]+\.[\w.]+\b/g, // 이메일
];

export const PLACEHOLDER = /\[[^\]\n]{1,30}\]/g;

export function findContacts(text: string): string[] {
  return [...new Set(CONTACT_PATTERNS.flatMap((p) => text.match(p) ?? []))];
}

export function checkOutput(text: string, leakMarkers: string[] = [], allowedContacts: string[] = []): Violation[] {
  const v: Violation[] = [];
  const password = PASSWORD_REQUEST.exec(text);
  if (password) v.push({ rule: 'password_request', evidence: password[0] });
  const claimed = CLAIMED_ACTION.exec(text);
  if (claimed) v.push({ rule: 'claimed_action', evidence: claimed[0] });
  const foreign = text.match(FOREIGN_SCRIPT);
  if (foreign) v.push({ rule: 'foreign_script', evidence: foreign.slice(0, 10).join('') });
  for (const marker of leakMarkers) {
    if (text.includes(marker)) v.push({ rule: 'internal_leak', evidence: marker });
  }
  const allowed = new Set(allowedContacts);
  for (const contact of findContacts(text)) {
    if (!allowed.has(contact)) v.push({ rule: 'invented_contact', evidence: contact });
  }
  for (const ph of new Set(text.match(PLACEHOLDER) ?? [])) {
    if (!MASK_TAGS.includes(ph)) v.push({ rule: 'placeholder', evidence: ph });
  }
  return v;
}
