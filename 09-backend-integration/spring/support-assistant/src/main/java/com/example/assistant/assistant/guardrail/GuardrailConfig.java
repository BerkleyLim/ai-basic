package com.example.assistant.assistant.guardrail;

import com.example.assistant.rag.chunk.MarkdownChunker.SourceDocument;
import com.example.assistant.rag.document.SampleDocuments;
import com.example.assistant.rag.search.AccessRoles;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.List;
import java.util.Set;

/**
 * step08: 가드레일 Bean. 내부 금액 목록(leak markers)은 <b>앱 기동 시 샘플 문서에서 계산</b>한다 (06 pipeline.py LEAK_MARKERS 와 같게).
 * 손으로 "5,000원" 을 적어 두면 내부 문서가 바뀔 때 놓친다. 운영에서는 등록된 문서(DB)에서 다시 계산해야 한다 (실습 과제).
 */
@Slf4j
@Configuration
@EnableConfigurationProperties(GuardrailProperties.class)
public class GuardrailConfig {

    @Bean
    public DraftGuardrails draftGuardrails(GuardrailProperties props) {
        List<SourceDocument> docs = SampleDocuments.load();
        Set<String> markers = OutputGuardrails.internalOnlyAmounts(
                docs.stream().filter(d -> AccessRoles.ADMIN.equals(d.accessRole())).map(SourceDocument::body).toList(),
                docs.stream().filter(d -> !AccessRoles.ADMIN.equals(d.accessRole())).map(SourceDocument::body).toList());
        log.info("guardrail minSimilarity={} leakMarkers={}", props.minSimilarity(), markers);
        return new DraftGuardrails(props.minSimilarity(), Set.copyOf(markers));
    }
}
