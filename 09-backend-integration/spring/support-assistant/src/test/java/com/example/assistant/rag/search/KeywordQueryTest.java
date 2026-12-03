package com.example.assistant.rag.search;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

/** step07: 질문 → 키워드 단어 (04-rag/retriever.py keyword_search 와 같은 규칙) */
class KeywordQueryTest {

    @Test
    void 공백으로_자르고_양끝_문장부호를_뗀다() {
        assertThat(KeywordQuery.words("환불은 언제 들어오나요?")).containsExactly("환불은", "언제", "들어오나요");
        assertThat(KeywordQuery.tsquery("환불은 언제 들어오나요?")).isEqualTo("환불은 | 언제 | 들어오나요");
        assertThat(KeywordQuery.words("~정말?! 배송.. ,취소,")).containsExactly("정말", "배송", "취소");
    }

    @Test
    void 한_글자와_특수문자_단어는_버린다_하이픈은_허용() {
        assertThat(KeywordQuery.words("a 안 10일 010-1234 x&y 'or' a:b (괄호)"))
                .containsExactly("10일", "010-1234");
    }

    @Test
    void 단어가_없으면_null_검색_안_함() {
        assertThat(KeywordQuery.tsquery("? ! 가 ~")).isNull();
        assertThat(KeywordQuery.tsquery("   ")).isNull();
        assertThat(KeywordQuery.tsquery("--")).isNull();   // 하이픈만 → 빈 문자열 → isalnum False
    }
}
