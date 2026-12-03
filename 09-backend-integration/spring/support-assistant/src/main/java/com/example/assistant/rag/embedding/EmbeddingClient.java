package com.example.assistant.rag.embedding;

import java.util.List;

/**
 * 임베딩 호출 인터페이스 (step06). 문장 → 숫자 벡터.
 *
 * LlmClient 와 같은 이유로 인터페이스 뒤에 둔다: Ollama(개발) ↔ vLLM·TEI(운영) 를 base-url 만 바꿔 교체.
 * 주의: <b>문서와 질문은 같은 모델</b>로 임베딩해야 한다. 모델을 바꾸면 저장된 벡터를 전부 다시 만든다
 * (그래서 조각마다 embedding_model 을 같이 저장한다).
 */
public interface EmbeddingClient {

    /** 여러 문장을 한 번에(배치). 결과 순서 = 입력 순서. 각 벡터 길이 = dimensions() */
    List<float[]> embed(List<String> texts);

    /** 저장할 모델 이름 (document_chunk.embedding_model) */
    String model();

    /** 기대하는 벡터 차원 (테이블 vector(1024) 와 같아야 한다) */
    int dimensions();
}
