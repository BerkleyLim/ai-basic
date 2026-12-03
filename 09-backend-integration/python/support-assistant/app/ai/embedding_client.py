"""임베딩 호출 인터페이스 (step06, Spring 의 EmbeddingClient).

LlmClient 와 같은 자리: DocumentService 는 이 추상 클래스만 안다.
Ollama(bge-m3) ↔ vLLM/TEI 임베딩 서버 교체 = 구현체·base_url 교체 (JDBC 드라이버 교체와 같다).
"""

from abc import ABC, abstractmethod


class EmbeddingClient(ABC):

    @property
    @abstractmethod
    def model(self) -> str:
        """어떤 모델로 만든 벡터인지 (document_chunk.embedding_model 에 같이 저장 → 모델 교체 시 재적재 대상)."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """문장 여러 개를 **한 번에** (배치). 결과 순서 = 입력 순서. 차원이 설정과 다르면 EmbeddingDimensionError."""

    def close(self) -> None:
        """앱 종료 때 자원 정리 (HTTP 연결 등)."""
