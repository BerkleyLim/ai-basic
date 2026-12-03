/**
 * 임베딩 클라이언트 인터페이스 (step06, = Spring 의 EmbeddingClient).
 *
 * LlmClient 처럼 인터페이스 뒤에 숨긴다 → Ollama(bge-m3) ↔ vLLM/TEI 임베딩 서버 교체는 구현체·설정만 바꾼다.
 * 문서 등록(step06)과 질문 검색(step07)이 **같은 모델**을 써야 벡터끼리 비교가 된다 → model 을 같이 저장한다.
 */
export interface EmbeddingClient {
  /** 저장할 때 같이 남길 모델 이름 (document_chunk.embedding_model). 모델을 바꾸면 재등록 대상을 찾는 근거 */
  readonly model: string;
  /** 벡터 차원. 테이블 컬럼 vector(1024) 와 같아야 한다 */
  readonly dims: number;
  /** 여러 문장을 한 번에 (배치). 결과 순서 = 입력 순서 */
  embed(texts: string[]): Promise<number[][]>;
}
