"""03 단계 공통 설정: 임베딩 클라이언트, DB 접속 정보. (Spring 의 @Configuration 같은 것)

임베딩도 LLM 과 똑같이 Ollama(개발) / vLLM·TEI(운영) 의 **OpenAI 호환 API** 로 부른다.
  POST /v1/embeddings  {"model": "bge-m3", "input": ["문장1", "문장2"]}  →  [[1024개 숫자], [1024개 숫자]]
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama",
)

# 임베딩 모델. 문서와 질문은 **반드시 같은 모델**로 만든다. 바꾸면 저장된 벡터를 전부 다시 만들어야 한다.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "bge-m3")
EMBEDDING_DIM = 1024  # bge-m3 의 차원. 테이블의 vector(1024) 와 같아야 한다

# docker compose 의 pgvector (포트 5433)
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://ai:ai@localhost:5433/ai_basic")


def embed(texts: list[str]) -> list[list[float]]:
    """문장 여러 개를 한 번에 벡터로. (한 번에 묶어 보내야 빠르다 = 배치)"""
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [d.embedding for d in response.data]


def to_pgvector(vector: list[float]) -> str:
    """파이썬 리스트 → pgvector 가 읽는 문자열 '[0.1,0.2,...]'. SQL 에서 %s::vector 로 넘긴다."""
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"
