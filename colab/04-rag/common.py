"""04 단계 공통 설정: LLM·임베딩 클라이언트, DB 주소. (Spring 의 @Configuration 같은 것)

LLM(qwen2.5:7b) 과 임베딩(bge-m3) 둘 다 같은 Ollama 서버의 OpenAI 호환 API 를 쓴다.
운영에서는 LLM → vLLM, 임베딩 → vLLM/TEI 로 base_url 만 바꾼다.
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama",
)
LLM_MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "bge-m3")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://ai:ai@localhost:5433/ai_basic")


def embed(texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [d.embedding for d in response.data]


def to_pgvector(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"
