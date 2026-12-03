package com.example.assistant.rag.search;

import com.example.assistant.common.BadRequestException;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * step07: 검색 품질 확인용 API (상담원·고객 화면용이 아니다). 초안은 /assistant/tickets/{id}/draft 가 쓴다.
 *
 *   GET /documents/search?q=환불은 언제 들어오나요?&k=4     X-User-Role: agent(기본) | admin
 *
 * 같은 질문을 agent / admin 으로 보내 보면 권한 필터가 SQL 에서 걸리는지 눈으로 확인할 수 있다.
 */
@RestController
@RequestMapping("/documents")
@RequiredArgsConstructor
public class DocumentSearchController {

    private final DocumentRetriever retriever;

    public record SearchResult(String title, String section, String sourceUri, double score) {
    }

    @GetMapping("/search")
    public List<SearchResult> search(@RequestParam String q,
                                     @RequestParam(defaultValue = "4") int k,
                                     @RequestHeader(value = AccessRoles.HEADER, required = false) String role) {
        if (q.isBlank()) throw new BadRequestException("q 가 비어 있습니다");
        if (k < 1 || k > 20) throw new BadRequestException("k 는 1~20 이어야 합니다");
        List<String> roles = AccessRoles.visibleTo(AccessRoles.parse(role));
        return retriever.hybridSearch(q, roles, k).stream()
                .map(h -> new SearchResult(h.title(), h.section(), h.sourceUri(), h.score()))
                .toList();
    }
}
