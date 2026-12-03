package com.example.assistant.rag.embedding;

/**
 * 응답 벡터 차원 ≠ 설정 dimensions (step06).
 * 예: 모델을 1024 차원 bge-m3 → 768 차원 모델로 바꿨는데 테이블은 vector(1024) 그대로.
 * DB 에 넣기 전에(그리고 이상한 벡터로 검색하기 전에) 즉시 멈춘다 → 우리 쪽 설정 오류라 500.
 */
public class EmbeddingDimensionMismatchException extends RuntimeException {
    public EmbeddingDimensionMismatchException(String model, int expected, int actual) {
        super("임베딩 차원 불일치: model=%s 설정 dimensions=%d, 응답=%d. 모델을 바꿨다면 테이블 vector(N) 과 설정을 같이 바꾸고 전부 재등록하세요."
                .formatted(model, expected, actual));
    }
}
