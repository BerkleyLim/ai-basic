package practice.step06;

import org.junit.jupiter.api.Test;
import practice.step06.MarkdownChunker.Chunk;
import practice.step06.MarkdownChunker.Section;
import practice.step06.MarkdownChunker.SourceDocument;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Step06 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 기대값은 04-rag/chunker.py 실측 그대로 (샘플 문서는 src/test/resources/docs/ = 04-rag/sample_docs 복사본).
 */
class MarkdownChunkerTest {

    private static final List<String> FILES = List.of(
            "account_security.md", "internal_compensation.md", "refund_policy.md", "shipping_policy.md");

    private static SourceDocument load(String file) {
        try (InputStream in = MarkdownChunkerTest.class.getResourceAsStream("/docs/" + file)) {
            return MarkdownChunker.parse(file, "docs/" + file, new String(in.readAllBytes(), StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @Test
    void front_matter_에서_제목과_권한() {
        SourceDocument internal = load("internal_compensation.md");
        assertThat(internal.title()).isEqualTo("보상 및 예외 처리 기준 (내부)");
        assertThat(internal.accessRole()).isEqualTo("admin");
        assertThat(internal.sourceUri()).isEqualTo("docs/internal_compensation.md");
        assertThat(internal.body()).doesNotContain("access_role").startsWith("\n# 보상 및 예외 처리 기준 (내부)");
        assertThat(load("refund_policy.md").accessRole()).isEqualTo("agent");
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
    }

    @Test
    void 긴_섹션은_줄단위로_자르고_끝_overlap_글자를_다음_조각_앞에() {
        String text = "첫째 줄은 열 글자다요\n둘째 줄도 열 글자다요\n셋째 줄도 열 글자다요";
        assertThat(MarkdownChunker.splitLong(text, 25, 5)).containsExactly(
                "첫째 줄은 열 글자다요",
                "글자다요\n둘째 줄도 열 글자다요",
                "글자다요\n셋째 줄도 열 글자다요");
        assertThat(MarkdownChunker.splitLong(text, 25, 0)).containsExactly(
                "첫째 줄은 열 글자다요", "둘째 줄도 열 글자다요", "셋째 줄도 열 글자다요");
        assertThat(MarkdownChunker.splitLong("짧은 글", 25, 5)).containsExactly("짧은 글");
    }

    @Test
    void 조각마다_머리말과_0부터_index() {
        String body = "# FAQ\n\n## 가. 첫 섹션\n내용 A\n\n## 나. 둘째 섹션\n내용 B\n";
        List<Chunk> chunks = MarkdownChunker.chunk("FAQ", body, 300, 50);
        assertThat(chunks).containsExactly(
                new Chunk(0, "가. 첫 섹션", "[FAQ > 가. 첫 섹션]\n내용 A"),
                new Chunk(1, "나. 둘째 섹션", "[FAQ > 나. 둘째 섹션]\n내용 B"));
    }

    @Test
    void 샘플_4개는_17조각_파이썬과_글자까지_같다() {
        List<Integer> counts = FILES.stream().map(MarkdownChunkerTest::load)
                .map(d -> MarkdownChunker.chunk(d.title(), d.body(), 300, 50).size()).toList();
        assertThat(counts).containsExactly(4, 3, 5, 5);
        assertThat(counts.stream().mapToInt(Integer::intValue).sum()).isEqualTo(17);

        SourceDocument account = load("account_security.md");
        assertThat(MarkdownChunker.chunk(account.title(), account.body(), 300, 50).getFirst()).isEqualTo(new Chunk(0,
                "1. 비밀번호 재설정", """
                [계정 및 보안 안내 > 1. 비밀번호 재설정]
                로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.
                상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.
                고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다."""));
    }
}
