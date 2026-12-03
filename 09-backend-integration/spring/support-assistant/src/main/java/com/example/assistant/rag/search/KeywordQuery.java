package com.example.assistant.rag.search;

import java.util.Arrays;
import java.util.List;

/**
 * 질문 → 키워드 검색용 tsquery 문자열 (step07, 순수 함수). 원본: 04-rag/retriever.py 의 keyword_search 앞부분
 *
 *   "환불은 언제 들어오나요?" → 단어 [환불은, 언제, 들어오나요] → "환불은 | 언제 | 들어오나요" (OR)
 *
 * 규칙: 공백으로 자름 → 양끝 ?.!,~ 제거 → 길이 2 이상 & (하이픈 뺀 나머지가) 글자/숫자만.
 * 글자/숫자만 남기므로 tsquery 문법 문자(&, |, !, :, 괄호, 따옴표)가 들어갈 수 없다. 그래도 SQL 에는
 * 반드시 <b>파라미터로 바인딩</b>한다 (문자열 이어 붙이기 = SQL 인젝션. 사용자 입력이 그대로 들어오는 자리다).
 *
 * 한계: 'simple' 설정은 조사를 못 뗀다 → "환불은" 과 "환불" 은 다른 단어. 그래서 벡터 검색과 같이 쓴다 (하이브리드).
 */
public final class KeywordQuery {

    private static final String STRIP = "?.!,~";

    private KeywordQuery() {
    }

    public static List<String> words(String question) {
        if (question == null) return List.of();
        return Arrays.stream(question.strip().split("\\s+"))
                .map(KeywordQuery::stripEnds)
                .filter(w -> w.codePointCount(0, w.length()) >= 2 && isAlnum(w.replace("-", "")))
                .toList();
    }

    /** 단어가 없으면 null (→ 키워드 검색은 빈 결과) */
    public static String tsquery(String question) {
        List<String> words = words(question);
        return words.isEmpty() ? null : String.join(" | ", words);
    }

    /** Python str.strip("?.!,~") 과 같게: 양끝에서 그 문자들을 계속 벗긴다 */
    static String stripEnds(String w) {
        int start = 0;
        int end = w.length();
        while (start < end && STRIP.indexOf(w.charAt(start)) >= 0) start++;
        while (end > start && STRIP.indexOf(w.charAt(end - 1)) >= 0) end--;
        return w.substring(start, end);
    }

    /** Python str.isalnum() 과 같게: 비어 있지 않고 전부 글자/숫자 (한글도 글자) */
    private static boolean isAlnum(String s) {
        return !s.isEmpty() && s.codePoints().allMatch(Character::isLetterOrDigit);
    }
}
