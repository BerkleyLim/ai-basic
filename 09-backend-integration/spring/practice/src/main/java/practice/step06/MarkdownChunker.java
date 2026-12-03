package practice.step06;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Step06 실습: 문서 → 조각(청크) 나누기. 원본 04-rag/chunker.py 와 결과가 글자까지 같아야 한다.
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
        // TODO 1: front matter (--- 로 감싼 머리말) 파싱 — FRONT_MATTER 패턴을 쓴다
        //   있으면: group(1) 의 줄마다 "key: value" (첫 ':' 기준, 앞뒤 공백 제거) → meta, body = group(2)
        //   없으면: body = text 그대로
        //   title 이 없으면 파일 이름에서 확장자 뺀 것, access_role 이 없으면 DEFAULT_ACCESS_ROLE
        throw new UnsupportedOperationException("TODO");
    }

    /** "## 제목" 기준으로 섹션 목록. "# 문서 제목" 줄은 버리고, 내용이 공백뿐인 섹션도 버린다. */
    public static List<Section> splitSections(String body) {
        // TODO 2: body.lines() 를 한 줄씩
        //   "## " 로 시작 → 지금까지 모은 줄을 섹션으로 닫고(공백뿐이면 버림), 새 섹션 제목 = 나머지.strip()
        //   "# "  로 시작 → 버림 (문서 제목)
        //   그 밖        → 지금 섹션에 모음
        //   섹션 본문 = 줄들을 "\n" 으로 이어 strip(). 첫 "## " 앞의 글은 제목 "" 인 섹션
        //   (힌트: addIfNotBlank 도우미를 쓰면 편하다)
        throw new UnsupportedOperationException("TODO");
    }

    private static void addIfNotBlank(List<Section> sections, String title, List<String> lines) {
        // TODO 2-1: lines 가 비어 있지 않고 이어 붙인 내용이 공백뿐이 아니면 Section 추가
        throw new UnsupportedOperationException("TODO");
    }

    /**
     * 긴 본문을 줄 단위로 maxChars 이하로 묶고, 다음 조각 앞에 이전 조각의 끝 overlap 글자를 붙인다.
     * Python 의 current[-overlap:] 와 같게: 문자(char) 단위. 샘플은 BMP 한글이라 Python(코드 포인트)과 결과가 같다.
     */
    public static List<String> splitLong(String text, int maxChars, int overlap) {
        // TODO 3: text 길이가 maxChars 이하면 [text] 그대로
        //   아니면 줄 단위로 current 에 "줄 + \n" 을 모은다.
        //   current 가 비어 있지 않고 (current 길이 + 줄 길이 + 1) > maxChars 이면
        //     → current.strip() 을 조각으로 내보내고, current = current 의 끝 overlap 글자 (overlap 0 이면 "")
        //   마지막에 current 가 공백뿐이 아니면 strip() 해서 조각으로
        //   (Python: current[-overlap:] — 길이가 overlap 보다 짧으면 전체)
        throw new UnsupportedOperationException("TODO");
    }

    /** 문서 → 조각 목록. index 는 문서 안에서 0부터. */
    public static List<Chunk> chunk(String title, String body, int maxChars, int overlap) {
        // TODO 4: 섹션마다 splitLong → 조각마다 "[문서제목 > 섹션제목]\n" + 조각, index 는 0부터 문서 전체에서 이어서
        throw new UnsupportedOperationException("TODO");
    }
}
