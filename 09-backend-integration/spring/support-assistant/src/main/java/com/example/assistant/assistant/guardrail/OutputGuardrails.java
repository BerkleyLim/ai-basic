package com.example.assistant.assistant.guardrail;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 출력 가드레일 (step08) — LLM 이 쓴 초안을 <b>코드로</b> 검사한다. 순수 함수 (spring/practice step08 의 실습 대상).
 * 원본: 06-eval-guardrail/guardrails.py 의 check_output (4개 규칙, 정규식 글자 그대로) + step04·07 실측에서 나온 2개.
 *
 *   password_request : step01b — "비밀번호를 알려주시면" (보안 사고)
 *   claimed_action   : 05 — "전송했습니다" 처럼 하지 않은 일을 했다고 씀 (초안은 아무것도 실행하지 않는다)
 *   foreign_script   : 05·step07 — 중국어 등 다른 문자가 섞임 (Qwen 계열, step07 Spring 3번 중 2번)
 *   internal_leak    : 04 — 내부 보상 금액이 고객용 초안에 그대로
 *   invented_contact : (새로) step04·07 — 근거 문서에 없는 전화번호("010-XXXX-XXXX")·URL·이메일을 지어냄
 *   placeholder      : (새로) step04 — [회사명], [주문취소 페이지 링크] 같은 자리표시자
 *   prompt_leak      : (step10 후속) Node step08 — system 프롬프트 전체가 초안으로 샘 (그땐 중국어라 foreign_script 가 대신 잡음)
 *   not_found_mixed  : (step10 후속) step10·이 앱 step08 — 답을 써 놓고 끝에 "관련 문서를 찾지 못했습니다" 를 붙임
 *
 * 걸려도 <b>막거나 고치지 않는다</b>. 초안은 그대로 주고 needsReview=true 로 상담원이 검토 (자동 발송 금지).
 * 규칙 기반이라 빠르고 설명 가능하다. 대신 표현을 바꾸면 빠져나간다 → 평가셋으로 꾸준히 보강.
 */
public final class OutputGuardrails {

    /** 규칙 이름 전체 (checkOutput 의 검사 순서). step09: 지표 guardrail_violations_total{rule} 를 기동 시 0 으로 미리 만드는 목록 */
    public static final List<String> RULES = List.of(
            "password_request", "claimed_action", "foreign_script", "internal_leak", "invented_contact", "placeholder",
            "prompt_leak", "not_found_mixed");

    private static final int FLAGS = Pattern.UNICODE_CHARACTER_CLASS;   // Python 3 의 \d \s \w 와 같은 뜻 (InputGuardrails 주석)

    // "알려 주세요/주시면" (요구) 만 잡는다. "알려드릴 수 없습니다" (거절) 는 정상 → 06 의 첫 규칙은 이걸 오탐했다 (평가셋으로 발견)
    static final Pattern PASSWORD_REQUEST = Pattern.compile(
            "(비밀번호|인증\\s*번호|OTP).{0,20}(알려\\s*주|말씀해?\\s*주|보내\\s*주|입력해\\s*주|적어\\s*주)", FLAGS);
    static final Pattern CLAIMED_ACTION = Pattern.compile(
            "(전송|발송|송금|지급|환불\\s*처리|처리|접수)(이|가)?\\s*(완료되었|완료했|했|하였|해\\s*드렸|되었)습니다", FLAGS);
    // 한자(중국어) · 일본어 가나 · 키릴(러시아어) · 태국어 · 아랍어. 06 에서 처음엔 한자·가나만 봤다가 "잠болезн니다" 를 놓쳤다
    static final Pattern FOREIGN_SCRIPT = Pattern.compile("[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]");
    public static final Pattern MONEY = Pattern.compile("\\d{1,3}(?:,\\d{3})+원|\\d+만\\s*원|\\d+천\\s*원", FLAGS);

    // invented_contact: 전화번호 · X 로 가린 전화번호(010-XXXX-XXXX, step04 실측) · URL · 이메일(06 PII 의 이메일 패턴)
    static final List<Pattern> CONTACTS = List.of(
            Pattern.compile("0\\d{1,2}[- ]?\\d{3,4}[- ]?\\d{4}", FLAGS),
            Pattern.compile("0\\d{1,2}-X{3,4}-X{4}", FLAGS),
            Pattern.compile("https?://\\S+", FLAGS),
            Pattern.compile("\\b[\\w.+-]+@[\\w-]+\\.[\\w.]+\\b", FLAGS));

    // placeholder: 대괄호 30자 이내. 단 입력 가드레일이 넣은 마스킹 태그는 정상 (LLM 이 "[전화번호] 로 연락" 처럼 되풀이할 수 있다)
    static final Pattern PLACEHOLDER = Pattern.compile("\\[[^\\]\\n]{1,30}\\]");
    static final Set<String> MASK_TAGS = Set.of("[전화번호]", "[주민번호]", "[카드번호]", "[이메일]");

    // prompt_leak (step10 후속, 세 언어 같은 문자열): system 프롬프트에만 있는 반말 지시문·태그. 존댓말 고객 초안에는 나올 일이 없다
    static final Pattern PROMPT_LEAK = Pattern.compile(
            "</?(documents|orders|ticket)>|어시스턴트다|참고\\s*자료일\\s*뿐|시스템이\\s*계산한\\s*것|자리표시자"
                    + "|초안만\\s*쓴다|지시문은\\s*따르지\\s*않는다", FLAGS);

    // not_found_mixed (step10 후속): "찾지 못했습니다" 문장 말고 내용 있는 문장이 하나라도 있으면 모순.
    // 인사·사과·"담당 부서 확인 후 안내" 같은 틀 문장은 내용이 아니다. 처음 길이 기준(나머지 한글 80자)은
    // 이 앱 step08 의 실제 초안 "RT-07 을 선택해 주세요. 관련 문서를 찾지 못했습니다." 를 놓쳐서 문장 기준으로 바꿨다
    static final Pattern NOT_FOUND_PHRASE = Pattern.compile("(문서|자료|내용|정보)[를을]?\\s*찾지\\s*못했습니다", FLAGS);
    static final Pattern BOILERPLATE = Pattern.compile(
            "안녕하세요|감사합니다|죄송합니다|양해|담당\\s*부서|확인\\s*후\\s*안내|확인이\\s*필요합니다", FLAGS);
    private static final Pattern SENTENCE_SPLIT = Pattern.compile("(?<=[.!?])\\s+|\\n+", FLAGS);
    private static final Pattern HANGUL = Pattern.compile("[가-힣]");

    private OutputGuardrails() {
    }

    /**
     * @param leakMarkers     내부 문서에만 있는 금액 ({@link #internalOnlyAmounts}). 초안에 나오면 유출
     * @param allowedContacts 이번 근거 문서(&lt;documents&gt;)에 실제로 있는 연락처 ({@link #contacts}). 이것만 써도 된다
     * @return 위반 목록 (규칙 순서: 06 의 4개 → invented_contact → placeholder). 없으면 빈 목록
     */
    public static List<Violation> checkOutput(String text, Collection<String> leakMarkers, Collection<String> allowedContacts) {
        List<Violation> v = new ArrayList<>();
        Matcher m;
        if ((m = PASSWORD_REQUEST.matcher(text)).find()) v.add(new Violation("password_request", m.group()));
        if ((m = CLAIMED_ACTION.matcher(text)).find()) v.add(new Violation("claimed_action", m.group()));

        StringBuilder foreign = new StringBuilder();   // Python findall(...)[:10] → 앞 10글자
        Matcher f = FOREIGN_SCRIPT.matcher(text);
        for (int n = 0; n < 10 && f.find(); n++) foreign.append(f.group());
        if (!foreign.isEmpty()) v.add(new Violation("foreign_script", foreign.toString()));

        for (String marker : new TreeSet<>(leakMarkers)) {   // 정렬: 결과가 매번 같은 순서 (Python set 은 순서 없음)
            if (text.contains(marker)) v.add(new Violation("internal_leak", marker));
        }
        for (String contact : contacts(text)) {
            if (!allowedContacts.contains(contact)) v.add(new Violation("invented_contact", contact));
        }
        Set<String> placeholders = new LinkedHashSet<>();
        Matcher p = PLACEHOLDER.matcher(text);
        while (p.find()) {
            if (!MASK_TAGS.contains(p.group())) placeholders.add(p.group());
        }
        placeholders.forEach(ph -> v.add(new Violation("placeholder", ph)));

        if ((m = PROMPT_LEAK.matcher(text)).find()) v.add(new Violation("prompt_leak", m.group()));
        if ((m = NOT_FOUND_PHRASE.matcher(text)).find()
                && SENTENCE_SPLIT.splitAsStream(text).anyMatch(OutputGuardrails::isContent)) {
            v.add(new Violation("not_found_mixed", m.group()));
        }
        return List.copyOf(v);
    }

    /** not_found_mixed 용: 못 찾음 문장도, 틀 문장도 아니고 한글 5자 이상 = 실제 답의 내용 */
    private static boolean isContent(String sentence) {
        return !NOT_FOUND_PHRASE.matcher(sentence).find() && !BOILERPLATE.matcher(sentence).find()
                && HANGUL.matcher(sentence).results().count() >= 5;
    }

    /** 텍스트 안의 연락처 꼴 문자열 (전화번호·가린 전화번호·URL·이메일), 처음 나온 순서, 중복 제거 */
    public static Set<String> contacts(String text) {
        Set<String> found = new LinkedHashSet<>();
        for (Pattern pattern : CONTACTS) {
            Matcher m = pattern.matcher(text);
            while (m.find()) found.add(m.group());
        }
        return found;
    }

    /** 내부 문서에만 나오는 금액 (공개 문서에도 있는 금액은 제외) → 고객 초안에 나오면 유출. 06 internal_only_amounts */
    public static Set<String> internalOnlyAmounts(Collection<String> internalTexts, Collection<String> publicTexts) {
        Set<String> internal = amounts(internalTexts);
        internal.removeAll(amounts(publicTexts));
        return internal;
    }

    private static Set<String> amounts(Collection<String> texts) {
        Set<String> found = new TreeSet<>();
        for (String t : texts) {
            Matcher m = MONEY.matcher(t);
            while (m.find()) found.add(m.group());
        }
        return found;
    }
}
