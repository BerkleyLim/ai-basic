package com.example.assistant.rag.search;

/**
 * 검색 결과 한 줄 = 문서 조각 하나 (step07). 원본: 04-rag/retriever.py 의 Hit
 *
 * score 의 뜻은 검색 방식마다 다르다 — vector: 유사도(1 - 코사인 거리), keyword: ts_rank, hybrid: RRF 점수.
 * 단위가 달라서 vector 점수와 keyword 점수를 더하면 안 된다 (그래서 RRF 는 점수 대신 순위를 쓴다).
 */
public record SearchHit(long chunkId, long documentId, String title, String section, String sourceUri,
                        String content, double score) {

    public SearchHit withScore(double newScore) {
        return new SearchHit(chunkId, documentId, title, section, sourceUri, content, newScore);
    }
}
