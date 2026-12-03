package com.example.assistant.rag.document;

import com.example.assistant.rag.chunk.MarkdownChunker;
import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

/**
 * 앱 안에 넣어 둔 샘플 FAQ·규정 문서 4개 (src/main/resources/docs/*.md, 04-rag/sample_docs 복사본).
 * 앱이 저장소의 다른 폴더에 기대지 않도록 클래스패스에서 읽는다 (jar 로 배포해도 같이 들어간다).
 */
public final class SampleDocuments {

    private SampleDocuments() {
    }

    public static List<SourceDocument> load() {
        try {
            Resource[] resources = new PathMatchingResourcePatternResolver().getResources("classpath:docs/*.md");
            return Arrays.stream(resources)
                    .sorted(Comparator.comparing(Resource::getFilename))   // 04-rag 의 sorted(glob) 과 같은 순서
                    .map(SampleDocuments::read)
                    .toList();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static SourceDocument read(Resource r) {
        try {
            String text = r.getContentAsString(StandardCharsets.UTF_8);
            return MarkdownChunker.parse(r.getFilename(), "docs/" + r.getFilename(), text);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
