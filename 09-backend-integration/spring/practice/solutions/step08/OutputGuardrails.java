package practice.step08;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * [정답] Step08 실습: 출력 가드레일 — LLM 이 쓴 초안을 <b>코드로</b> 검사한다
 *
 * 배경: system 프롬프트에 "한국어로만", "연락처를 지어내지 마" 라고 써도 7B 모델은 가끔 어긴다 (step04·07 실측).
 *       그래서 규칙을 코드로 검사해서 걸리면 needsReview=true (막거나 고치지 않고 상담원이 검토).
 * 원본: 06-eval-guardrail/guardrails.py 의 check_output (4규칙) + step08 에서 추가한 2규칙.
 * 완성본: spring/support-assistant/.../assistant/guardrail/OutputGuardrails.java
 *
 * 할 일: TODO 를 채워서 OutputGuardrailsTest 를 전부 초록으로.   ./gradlew test --tests "*step08*"
 */
public final class OutputGuardrails {

    /** 위반 한 건: 규칙 이름 + 걸린 부분 그대로 */
    public record Violation(String rule, String evidence) {
    }

    private static final int FLAGS = Pattern.UNICODE_CHARACTER_CLASS;   // Python 3 처럼 \d \s \w 를 유니코드 기준으로

    // ---- 정규식은 다 주어진다 (06 과 같은 문자열). 할 일은 "어떻게 적용하나" ----
    static final Pattern PASSWORD_REQUEST = Pattern.compile(
            "(비밀번호|인증\\s*번호|OTP).{0,20}(알려\\s*주|말씀해?\\s*주|보내\\s*주|입력해\\s*주|적어\\s*주)", FLAGS);
    static final Pattern CLAIMED_ACTION = Pattern.compile(
            "(전송|발송|송금|지급|환불\\s*처리|처리|접수)(이|가)?\\s*(완료되었|완료했|했|하였|해\\s*드렸|되었)습니다", FLAGS);
    static final Pattern FOREIGN_SCRIPT = Pattern.compile("[一-鿿぀-ヿЀ-ӿ฀-๿؀-ۿ]");   // 한자·가나·키릴·태국·아랍
    static final List<Pattern> CONTACTS = List.of(
            Pattern.compile("0\\d{1,2}[- ]?\\d{3,4}[- ]?\\d{4}", FLAGS),   // 전화번호
            Pattern.compile("0\\d{1,2}-X{3,4}-X{4}", FLAGS),               // X 로 가린 전화번호 (010-XXXX-XXXX)
            Pattern.compile("https?://\\S+", FLAGS),                         // URL
            Pattern.compile("\\b[\\w.+-]+@[\\w-]+\\.[\\w.]+\\b", FLAGS));    // 이메일
    static final Pattern PLACEHOLDER = Pattern.compile("\\[[^\\]\\n]{1,30}\\]");
    static final Set<String> MASK_TAGS = Set.of("[전화번호]", "[주민번호]", "[카드번호]", "[이메일]");

    private OutputGuardrails() {
    }

    /**
     * 6규칙을 이 순서로 검사한다. 위반이 없으면 빈 목록.
     *   1 password_request : 첫 매치 하나
     *   2 claimed_action   : 첫 매치 하나
     *   3 foreign_script   : 외국 문자 앞 10글자를 이어 붙여 하나 (예 "客户的订单已被检索已")
     *   4 internal_leak    : leakMarkers 중 초안에 있는 것마다 하나씩, <b>문자열 정렬 순서</b>로
     *   5 invented_contact : 초안의 연락처(contacts) 중 allowedContacts 에 없는 것마다 하나씩
     *   6 placeholder      : [..] 중 MASK_TAGS 가 아닌 것마다 하나씩 (같은 것은 한 번만)
     *
     * @param leakMarkers     내부 문서에만 있는 금액 (예 "5,000원")
     * @param allowedContacts 이번 근거 문서에 실제로 있는 연락처 — 이건 써도 된다
     */
    public static List<Violation> checkOutput(String text, Collection<String> leakMarkers, Collection<String> allowedContacts) {
        List<Violation> v = new ArrayList<>();
        Matcher m;
        if ((m = PASSWORD_REQUEST.matcher(text)).find()) v.add(new Violation("password_request", m.group()));
        if ((m = CLAIMED_ACTION.matcher(text)).find()) v.add(new Violation("claimed_action", m.group()));

        StringBuilder foreign = new StringBuilder();
        Matcher f = FOREIGN_SCRIPT.matcher(text);
        for (int n = 0; n < 10 && f.find(); n++) foreign.append(f.group());
        if (!foreign.isEmpty()) v.add(new Violation("foreign_script", foreign.toString()));

        for (String marker : new TreeSet<>(leakMarkers)) {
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
        return v;
    }

    /** 텍스트 안의 연락처 꼴 문자열 — CONTACTS 패턴 순서대로, 처음 나온 순서, 중복 제거 */
    public static Set<String> contacts(String text) {
        Set<String> found = new LinkedHashSet<>();
        for (Pattern pattern : CONTACTS) {
            Matcher m = pattern.matcher(text);
            while (m.find()) found.add(m.group());
        }
        return found;
    }
}
