package practice.step06;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * [정답] Step06 실습: 문서 → 조각(청크) 나누기. 원본 04-rag/chunker.py 와 결과가 글자까지 같아야 한다.
 *
 * 전략 (Markdown 매뉴얼 기준):
 *   1. "## " 섹션 단위로 먼저 자른다 → 의미 단위 유지. "# " 문서 제목 줄은 버린다
 *   2. 섹션이 maxChars 보다 길면 줄 단위로 묶고, 앞 조각의 끝 overlap 글자를 다음 조각 앞에 붙인다
 *   3. 조각마다 "[문서 제목 > 섹션 제목]" 머리말 → 조각만 떼어 봐도 무슨 내용인지 안다
 *
 * 할 일: TODO 를 채워서 MarkdownChunkerTest 를 전부 초록으로.   ./gradlew test --tests "*step06*"
 * 막히면: solutions/step06/MarkdownChunker.java, 완성본: spring/support-assistant/.../rag/chunk/MarkdownChunker.java
 */
public final class MarkdownChunker {

    public static final String DEFAULT_ACCESS_ROLE = "agent";

    /** --- 로 감싼 머리말(front matter). Python: re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S) */
    private static final Pattern FRONT_MATTER = Pattern.compile("^---\\n(.*?)\\n---\\n(.*)$", Pattern.DOTALL);

    /** 등록할 문서 한 건 (front matter 를 읽은 뒤) */
    public record SourceDocument(String title, String accessRole, String sourceUri, String body) {
    }

    /** 섹션 (제목, 본문). 첫 "## " 앞의 글은 제목이 "" 인 섹션 */
    public record Section(String title, String text) {
    }

    /** 조각. content = 머리말 포함 (임베딩·LLM 에 넣는 텍스트) */
    public record Chunk(int index, String section, String content) {
    }

    private MarkdownChunker() {
    }

    /**
     * Markdown 파일 한 개 → SourceDocument. front matter 의 title / access_role 을 읽는다.
     * title 이 없으면 파일 이름(확장자 뺀 것), access_role 이 없으면 agent.
     */
    public static SourceDocument parse(String fileName, String sourceUri, String text) {
        Map<String, String> meta = new HashMap<>();
        String body = text;
        Matcher m = FRONT_MATTER.matcher(text);
        if (m.find()) {
            for (String line : m.group(1).split("\n", -1)) {
                int colon = line.indexOf(':');                     // Python str.partition(":")
                String key = colon < 0 ? line : line.substring(0, colon);
                String value = colon < 0 ? "" : line.substring(colon + 1);
                meta.put(key.strip(), value.strip());
            }
            body = m.group(2);
        }
        String stem = fileName.contains(".") ? fileName.substring(0, fileName.lastIndexOf('.')) : fileName;
        return new SourceDocument(
                meta.getOrDefault("title", stem),
                meta.getOrDefault("access_role", DEFAULT_ACCESS_ROLE),
                sourceUri,
                body);
    }

    /** "## 제목" 기준으로 섹션 목록. "# 문서 제목" 줄은 버리고, 내용이 공백뿐인 섹션도 버린다. */
    public static List<Section> splitSections(String body) {
        List<Section> sections = new ArrayList<>();
        String title = "";
        List<String> lines = new ArrayList<>();
        for (String line : body.lines().toList()) {
            if (line.startsWith("## ")) {
                addIfNotBlank(sections, title, lines);
                title = line.substring(3).strip();
                lines = new ArrayList<>();
            } else if (line.startsWith("# ")) {
                continue;
            } else {
                lines.add(line);
            }
        }
        addIfNotBlank(sections, title, lines);
        return sections;
    }

    private static void addIfNotBlank(List<Section> sections, String title, List<String> lines) {
        if (!lines.isEmpty() && !String.join("", lines).isBlank()) {
            sections.add(new Section(title, String.join("\n", lines).strip()));
        }
    }

    /**
     * 긴 본문을 줄 단위로 maxChars 이하로 묶고, 다음 조각 앞에 이전 조각의 끝 overlap 글자를 붙인다.
     * Python 의 current[-overlap:] 와 같게: 문자(char) 단위. 샘플은 BMP 한글이라 Python(코드 포인트)과 결과가 같다.
     */
    public static List<String> splitLong(String text, int maxChars, int overlap) {
        if (text.length() <= maxChars) {
            return List.of(text);
        }
        List<String> pieces = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        for (String line : text.lines().toList()) {
            if (!current.isEmpty() && current.length() + line.length() + 1 > maxChars) {
                pieces.add(current.toString().strip());
                String tail = overlap > 0 ? current.substring(Math.max(0, current.length() - overlap)) : "";
                current = new StringBuilder(tail);
            }
            current.append(line).append('\n');
        }
        if (!current.toString().isBlank()) {
            pieces.add(current.toString().strip());
        }
        return pieces;
    }

    /** 문서 → 조각 목록. index 는 문서 안에서 0부터. */
    public static List<Chunk> chunk(String title, String body, int maxChars, int overlap) {
        List<Chunk> chunks = new ArrayList<>();
        for (Section section : splitSections(body)) {
            for (String piece : splitLong(section.text(), maxChars, overlap)) {
                String header = "[" + title + " > " + section.title() + "]";
                chunks.add(new Chunk(chunks.size(), section.title(), header + "\n" + piece));
            }
        }
        return chunks;
    }
}
