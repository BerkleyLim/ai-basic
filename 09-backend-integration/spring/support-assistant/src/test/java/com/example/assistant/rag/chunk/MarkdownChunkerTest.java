package com.example.assistant.rag.chunk;

import com.example.assistant.rag.chunk.MarkdownChunker.Chunk;
import com.example.assistant.rag.chunk.MarkdownChunker.Section;
import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import com.example.assistant.rag.document.SampleDocuments;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * step06: 청커 결과가 04-rag/chunker.py 와 글자까지 같은지. 기대값은 Python 실측값 그대로 옮겼다.
 *   python -c "from chunker import *; ..."  (04-rag 폴더에서)
 */
class MarkdownChunkerTest {

    @Test
    void 샘플_4개는_17조각_파이썬과_같다() {
        List<SourceDocument> docs = SampleDocuments.load();
        Map<String, Integer> counts = docs.stream().collect(Collectors.toMap(SourceDocument::title,
                d -> MarkdownChunker.chunk(d.title(), d.body(), 300, 50).size()));

        assertThat(counts).containsExactlyInAnyOrderEntriesOf(Map.of(
                "계정 및 보안 안내", 4,
                "보상 및 예외 처리 기준 (내부)", 3,
                "환불 및 반품 규정", 5,
                "배송 안내", 5));
        assertThat(counts.values().stream().mapToInt(Integer::intValue).sum()).isEqualTo(17);

        SourceDocument account = docs.getFirst();   // 파일 이름순 첫 번째 = account_security.md
        assertThat(account.sourceUri()).isEqualTo("docs/account_security.md");
        Chunk first = MarkdownChunker.chunk(account.title(), account.body(), 300, 50).getFirst();
        assertThat(first.index()).isZero();
        assertThat(first.section()).isEqualTo("1. 비밀번호 재설정");
        assertThat(first.content()).isEqualTo("""
                [계정 및 보안 안내 > 1. 비밀번호 재설정]
                로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.
                상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.
                고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다.""");
    }

    @Test
    void front_matter_에서_제목과_권한을_읽는다() {
        SourceDocument internal = SampleDocuments.load().stream()
                .filter(d -> d.sourceUri().endsWith("internal_compensation.md")).findFirst().orElseThrow();
        assertThat(internal.title()).isEqualTo("보상 및 예외 처리 기준 (내부)");
        assertThat(internal.accessRole()).isEqualTo("admin");
        assertThat(internal.body()).doesNotContain("access_role").startsWith("\n# 보상 및 예외 처리 기준 (내부)");
    }

    @Test
    void front_matter_가_없으면_파일이름과_agent() {
        SourceDocument doc = MarkdownChunker.parse("faq_misc.md", "x/faq_misc.md", "## 질문\n답변\n");
        assertThat(doc.title()).isEqualTo("faq_misc");
        assertThat(doc.accessRole()).isEqualTo("agent");
        assertThat(doc.body()).isEqualTo("## 질문\n답변\n");
    }

    @Test
    void 섹션_자르기_문서제목_버림_빈섹션_버림() {
        String body = "# 문서 제목\n\n머리 문단\n\n## 가. 첫 섹션\n내용 A\n\n## 빈 섹션\n   \n\n## 나. 둘째 섹션\n내용 B\n";
        assertThat(MarkdownChunker.splitSections(body)).containsExactly(
                new Section("", "머리 문단"),
                new Section("가. 첫 섹션", "내용 A"),
                new Section("나. 둘째 섹션", "내용 B"));

        List<Chunk> chunks = MarkdownChunker.chunk("FAQ", body, 300, 50);
        assertThat(chunks).extracting(Chunk::index).containsExactly(0, 1, 2);
        assertThat(chunks.get(1).content()).isEqualTo("[FAQ > 가. 첫 섹션]\n내용 A");
    }

    @Test
    void 긴_섹션은_줄단위로_자르고_끝_overlap_글자를_다음_조각_앞에() {
        String text = "첫째 줄은 열 글자다요\n둘째 줄도 열 글자다요\n셋째 줄도 열 글자다요";
        // Python: split_long(t, 25, 5)
        assertThat(MarkdownChunker.splitLong(text, 25, 5)).containsExactly(
                "첫째 줄은 열 글자다요",
                "글자다요\n둘째 줄도 열 글자다요",
                "글자다요\n셋째 줄도 열 글자다요");
        assertThat(MarkdownChunker.splitLong(text, 25, 0)).containsExactly(
                "첫째 줄은 열 글자다요", "둘째 줄도 열 글자다요", "셋째 줄도 열 글자다요");
        assertThat(MarkdownChunker.splitLong("짧은 글", 25, 5)).containsExactly("짧은 글");
    }
}
