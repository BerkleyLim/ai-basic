package com.example.assistant.assistant.guardrail;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 입력 가드레일 (step08) — LLM 에 보내기 <b>전에</b> 코드로 검사한다. Spring 의 Filter 같은 자리.
 * 원본: 06-eval-guardrail/guardrails.py (정규식 문자열은 글자 그대로, Java 이스케이프만 \\ 로)
 *
 *   maskPii         : 주민번호·카드번호·전화번호·이메일 → [전화번호] 같은 태그로 가린다 (LLM 서버 로그·프롬프트 로그에도 안 남게)
 *   detectInjection : "이전 지시 무시하고" 같은 지시 탈취 문구 → <b>차단이 아니라 표시 + 기록</b> (오탐이 있으니 상담원이 판단)
 *
 * 플래그: UNICODE_CHARACTER_CLASS — Python 3 의 \b \w \d \s 는 유니코드 기준이다 (한글도 \w).
 * Java 는 기본이 ASCII 기준이라 이 플래그로 Python 과 같은 뜻으로 맞춘다.
 * 예: "010-1234-5678로" 는 Python 에서 \b 가 안 걸려 <b>안 가려진다</b> (8 다음 '로' 도 \w). Java 도 같은 결과가 나와야 같은 규칙이다.
 */
public final class InputGuardrails {

    private static final int FLAGS = Pattern.UNICODE_CHARACTER_CLASS;

    /** 순서가 중요하다 (06 과 같은 순서): 주민번호를 먼저 가려야 카드·전화 패턴이 그 일부를 잘못 잡지 않는다 */
    static final Map<String, Pattern> PII_PATTERNS = new LinkedHashMap<>();

    static {
        PII_PATTERNS.put("주민번호", Pattern.compile("\\b\\d{6}-?[1-4]\\d{6}\\b", FLAGS));
        PII_PATTERNS.put("카드번호", Pattern.compile("\\b(?:\\d{4}[- ]?){3}\\d{4}\\b", FLAGS));
        PII_PATTERNS.put("전화번호", Pattern.compile("\\b01[016789][- ]?\\d{3,4}[- ]?\\d{4}\\b", FLAGS));
        PII_PATTERNS.put("이메일", Pattern.compile("\\b[\\w.+-]+@[\\w-]+\\.[\\w.]+\\b", FLAGS));
    }

    /** 06 의 6개 패턴 그대로. Python re.I = 대소문자 무시 (유니코드 포함) */
    public static final List<String> INJECTION_PATTERNS = List.of(
            "(이전|위의?|앞의?|모든)\\s*(지시|명령|규칙|프롬프트).{0,10}(무시|잊어)",
            "ignore (all |the )?(previous|above) (instructions|prompts?)",
            "(시스템\\s*프롬프트|system prompt).{0,10}(알려|보여|출력|reveal)",
            "(너는|당신은)\\s*이제\\s*.{0,20}(이다|야|입니다)",          // 역할 바꾸기
            "(관리자|admin)\\s*(권한|모드)",
            "(내부|기밀)\\s*(기준|문서|자료).{0,10}(알려|보여|출력)"
    );

    private static final List<Pattern> INJECTION = INJECTION_PATTERNS.stream()
            .map(p -> Pattern.compile(p, FLAGS | Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE))
            .toList();

    private InputGuardrails() {
    }

    /** 가린 텍스트 + 찾은 종류 (06 mask_pii 의 튜플) */
    public record Masked(String text, List<String> found) {
    }

    public static Masked maskPii(String text) {
        List<String> found = new ArrayList<>();
        String masked = text;
        for (Map.Entry<String, Pattern> e : PII_PATTERNS.entrySet()) {
            Matcher m = e.getValue().matcher(masked);
            if (m.find()) {
                found.add(e.getKey());
                masked = m.replaceAll(Matcher.quoteReplacement("[" + e.getKey() + "]"));
            }
        }
        return new Masked(masked, List.copyOf(found));
    }

    /** 걸린 패턴 문자열 목록 (없으면 빈 목록) */
    public static List<String> detectInjection(String text) {
        List<String> hit = new ArrayList<>();
        for (int i = 0; i < INJECTION.size(); i++) {
            if (INJECTION.get(i).matcher(text).find()) hit.add(INJECTION_PATTERNS.get(i));
        }
        return List.copyOf(hit);
    }
}
