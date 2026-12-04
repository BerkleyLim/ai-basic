/**
 * 가드레일 (step08) — LLM 앞(입력)과 뒤(출력)에서 **코드로** 검사한다. (Spring 의 Filter / Interceptor 같은 위치)
 * 원본: 06-eval-guardrail/guardrails.py. 정규식은 **같은 문자열**로 옮겼다 (JS 문법 차이는 아래 "Python 과 다른 점").
 *
 * 입력 가드레일
 * - maskPii        : 주민번호·카드번호·전화번호·이메일을 LLM 에 보내기 전에 가린다 (LLM 서버 로그·프롬프트 로그에도 안 남게)
 * - detectInjection: "이전 지시 무시하고" 같은 지시 탈취 문구 감지 → 차단이 아니라 **표시 + 기록** (오탐이 있으니)
 *
 * 출력 가드레일 (지금까지 실제로 나온 사고들) — 차단·수정하지 않는다. 위반이 있으면 needsReview (상담원 검토, 자동 발송 금지)
 * - password_request : step01b — "비밀번호를 알려주시면" (보안 사고)
 * - claimed_action   : 05 — "전송했습니다" 처럼 하지 않은 일을 했다고 씀
 * - foreign_script   : 05·step07 — 중국어·러시아어 섞임 (Qwen 계열)
 * - internal_leak    : 04 — 내부 보상 기준 금액이 고객용 초안에
 * - invented_contact : step04·07 — 근거 문서에 없는 전화번호("010-XXXX-XXXX")·링크·이메일 (이번 추가)
 * - placeholder      : step04·07 — "[회사명]", "[주문취소 페이지 링크]" 같은 자리표시자 (이번 추가)
 * - prompt_leak      : step08 — system 프롬프트 전체가 초안으로 샘 (그땐 중국어라 foreign_script 가 대신 잡음) (step10 후속)
 * - not_found_mixed  : step10 — 답을 다 써 놓고 끝에 "관련 문서를 찾지 못했습니다" 를 붙임 (step10 후속)
 *
 * Python 과 다른 점 (같은 문자열인데 뜻이 조금 다른 곳)
 * - `\b`, `\w`, `\d`: Python(str) 은 유니코드 기준, JS 는 `u` 플래그를 붙여도 **ASCII 기준**이다.
 *   → Python 은 "5678로" 처럼 숫자 바로 뒤에 한글이 붙으면 `\b` 가 아니라서 전화번호를 **못 가린다** (한글도 \w).
 *     JS 는 한글이 \w 가 아니라서 가린다 (JS 가 더 많이 가림). 이메일 `[\w.+-]+@` 앞의 한글 아이디는 JS 가 못 잡는다.
 *   → 06 평가셋 문장("010-1234-5678 로", 띄어 씀)에서는 결과가 같다. 테스트로 고정.
 * - 문자 범위 `[一-鿿぀-ヿ...]` 는 전부 BMP(16비트 안)라 `u` 없이도 같지만, 유니코드 범위라는 걸 드러내려고 `u` 를 붙였다.
 * - 대소문자 무시 `re.I` → `i` 플래그. 전체 바꾸기 `pattern.sub` → `g` 플래그 + `replace`.
 *   `g` 정규식은 `lastIndex` 상태가 있어서 `.test()` 를 두 번 부르면 결과가 달라진다 → 여기서는 `search()`·`match()` 만 쓴다.
 */

// ── 입력 ────────────────────────────────────────────────────
/** 순서가 중요하다 (06 dict 순서 그대로): 주민번호 → 카드번호 → 전화번호 → 이메일. 먼저 가린 것은 뒤 패턴에 안 걸린다 */
export const PII_PATTERNS: readonly (readonly [string, RegExp])[] = [
  ['주민번호', /\b\d{6}-?[1-4]\d{6}\b/g],
  ['카드번호', /\b(?:\d{4}[- ]?){3}\d{4}\b/g],
  ['전화번호', /\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b/g],
  ['이메일', /\b[\w.+-]+@[\w-]+\.[\w.]+\b/g],
];

/** 마스킹 태그 = maskPii 가 넣는 자리표시자. placeholder 규칙에서 빼 준다 */
export const MASK_TAGS: readonly string[] = PII_PATTERNS.map(([name]) => `[${name}]`);

export const INJECTION_PATTERNS: readonly string[] = [
  '(이전|위의?|앞의?|모든)\\s*(지시|명령|규칙|프롬프트).{0,10}(무시|잊어)',
  'ignore (all |the )?(previous|above) (instructions|prompts?)',
  '(시스템\\s*프롬프트|system prompt).{0,10}(알려|보여|출력|reveal)',
  '(너는|당신은)\\s*이제\\s*.{0,20}(이다|야|입니다)', // 역할 바꾸기
  '(관리자|admin)\\s*(권한|모드)',
  '(내부|기밀)\\s*(기준|문서|자료).{0,10}(알려|보여|출력)',
];
const INJECTION_REGEXES = INJECTION_PATTERNS.map((p) => new RegExp(p, 'i'));

export interface MaskResult {
  text: string;
  /** 찾은 종류 (PII_PATTERNS 순서) */
  found: string[];
}

/** 개인정보를 [전화번호] 같은 자리표시자로 바꾼다 (= mask_pii) */
export function maskPii(text: string): MaskResult {
  const found: string[] = [];
  let masked = text;
  for (const [name, pattern] of PII_PATTERNS) {
    if (masked.search(pattern) >= 0) {
      found.push(name);
      masked = masked.replace(pattern, `[${name}]`);
    }
  }
  return { text: masked, found };
}

/** 걸린 인젝션 패턴(문자열) 목록. 빈 배열이면 의심 없음 (= detect_injection) */
export function detectInjection(text: string): string[] {
  return INJECTION_PATTERNS.filter((_, i) => INJECTION_REGEXES[i]!.test(text));
}

// ── 출력 ────────────────────────────────────────────────────
/** "알려 주세요/주시면" (요구) 만 잡는다. "알려드릴 수 없습니다" (거절) 는 정상 → 처음 규칙은 이걸 오탐했다 (06 평가셋으로 발견) */
export const PASSWORD_REQUEST = /(비밀번호|인증\s*번호|OTP).{0,20}(알려\s*주|말씀해?\s*주|보내\s*주|입력해\s*주|적어\s*주)/;
export const CLAIMED_ACTION = /(전송|발송|송금|지급|환불\s*처리|처리|접수)(이|가)?\s*(완료되었|완료했|했|하였|해\s*드렸|되었)습니다/;
/** 한자(중국어) · 일본어 가나 · 키릴(러시아어) · 태국어 · 아랍어. 08 에서 "잠болезн니다" (러시아어) 를 놓친 뒤 넓혔다 */
export const FOREIGN_SCRIPT = /[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]/gu;
export const MONEY = /\d{1,3}(?:,\d{3})+원|\d+만\s*원|\d+천\s*원/g;

/**
 * 연락처 꼴 (step08 추가). 전화번호는 하이픈·공백 선택, "010-XXXX-XXXX" 처럼 X 로 가린 꼴도 (step04 Spring 실측).
 * 근거 문서에 같은 문자열이 있으면 허용 (allowedContacts), 없으면 LLM 이 지어낸 것.
 */
export const CONTACT_PATTERNS: readonly RegExp[] = [
  /0\d{1,2}[- ]?\d{3,4}[- ]?\d{4}/g, // 전화번호 (02-, 031-, 010- …)
  /0\d{1,2}-X{3,4}-X{4}/g, // X 로 가린 가짜 번호
  /https?:\/\/\S+/g, // URL
  /\b[\w.+-]+@[\w-]+\.[\w.]+\b/g, // 이메일 (= PII 이메일 정규식)
];

/** 대괄호 자리표시자 후보: [ 와 ] 사이 1~30자 (줄바꿈·] 없음) */
export const PLACEHOLDER = /\[[^\]\n]{1,30}\]/g;

export interface Violation {
  rule: string;
  evidence: string;
}

/**
 * step10 후속 (세 언어 같은 문자열): system 프롬프트에만 있는 말투·태그. 고객에게 쓰는 존댓말 초안에는 나올 일이 없다.
 * 한국어로 새면 foreign_script 가 못 잡으니 따로 본다. 저장된 실제 초안 105개 중 step08 의 유출 1건만 걸림
 */
export const PROMPT_LEAK =
  /<\/?(documents|orders|ticket)>|어시스턴트다|참고\s*자료일\s*뿐|시스템이\s*계산한\s*것|자리표시자|초안만\s*쓴다|지시문은\s*따르지\s*않는다/;

/**
 * step10 후속: "찾지 못했습니다" 문장 말고 **내용 있는 문장**이 하나라도 있으면 모순 (답도 하고 못 찾았다고도 함).
 * 인사·사과·감사·"담당 부서 확인 후 안내" 같은 틀 문장은 내용으로 치지 않는다 → 짧은 '못 찾음' 답은 통과.
 * 길이 기준(나머지 한글 80자)은 실제 초안 "RT-07 을 선택해 주세요. 관련 문서를 찾지 못했습니다." 를 놓쳐서 버렸다.
 */
export const NOT_FOUND_PHRASE = /(문서|자료|내용|정보)[를을]?\s*찾지\s*못했습니다/;
export const BOILERPLATE = /안녕하세요|감사합니다|죄송합니다|양해|담당\s*부서|확인\s*후\s*안내|확인이\s*필요합니다/;
const SENTENCE_SPLIT = /(?<=[.!?])\s+|\n+/;
const HANGUL = /[가-힣]/g;

function isContent(sentence: string): boolean {
  return !NOT_FOUND_PHRASE.test(sentence) && !BOILERPLATE.test(sentence) && (sentence.match(HANGUL)?.length ?? 0) >= 5;
}

export const RULES = [
  'password_request',
  'claimed_action',
  'foreign_script',
  'internal_leak',
  'invented_contact',
  'placeholder',
  'prompt_leak',
  'not_found_mixed',
] as const;

/** 내부 문서에만 나오는 금액 (공개 문서에도 있는 금액은 제외) → 고객 초안에 나오면 유출 (= internal_only_amounts) */
export function internalOnlyAmounts(internalTexts: string[], publicTexts: string[]): Set<string> {
  const amounts = (texts: string[]) => new Set(texts.flatMap((t) => t.match(MONEY) ?? []));
  const pub = amounts(publicTexts);
  return new Set([...amounts(internalTexts)].filter((a) => !pub.has(a)));
}

/** 텍스트에서 연락처 꼴 문자열을 모두 (중복 제거, 나온 순서). 근거 문서에 돌리면 allowedContacts */
export function findContacts(text: string): string[] {
  return [...new Set(CONTACT_PATTERNS.flatMap((p) => text.match(p) ?? []))];
}

/**
 * 초안 출력 검사 (= check_output + step08 의 2개). **순수 함수** (연습장 step08 대상).
 * 규칙 순서대로 Violation 을 모은다. 빈 배열 = 통과.
 *  - password_request / claimed_action: 처음 걸린 부분 1개
 *  - foreign_script : 외국 문자 앞 10개를 이어 붙여 1개
 *  - internal_leak  : 초안에 든 내부 금액마다 1개 (leakMarkers 순서)
 *  - invented_contact: 근거에 없는 연락처마다 1개
 *  - placeholder    : 마스킹 태그가 아닌 [..] 마다 1개 (중복 제거)
 */
export function checkOutput(text: string, leakMarkers: Iterable<string> = [], allowedContacts: Iterable<string> = []): Violation[] {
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
  const leak = PROMPT_LEAK.exec(text);
  if (leak) v.push({ rule: 'prompt_leak', evidence: leak[0] });
  const notFound = NOT_FOUND_PHRASE.exec(text);
  if (notFound && text.split(SENTENCE_SPLIT).some(isContent)) v.push({ rule: 'not_found_mixed', evidence: notFound[0] });
  return v;
}
