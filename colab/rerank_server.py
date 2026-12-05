"""Colab 용 리랭커 서버 — TEI·vLLM 대신 쓰는 최소 대역 (04 노트북에서 백그라운드로 띄운다).

무엇을 배우나:
  - 04-rag/reranker.py 는 Jina 형식 `POST /v1/rerank` 만 안다. 서버가 무엇이든(vLLM, llama.cpp, TEI, 이 파일)
    **같은 HTTP 계약**이면 코드는 그대로다 (= JDBC 드라이버만 바꾸는 것과 같다).
  - Ollama 에는 rerank API 가 없어서(04 조사) Colab 에서는 sentence-transformers 의 CrossEncoder 로 직접 띄운다.
  - 운영(폐쇄망)에서는 이 파일이 아니라 TEI/vLLM 같은 서빙 엔진을 쓴다. 이건 실습용.

실행 (노트북이 해 준다):
  pip install sentence-transformers
  nohup python colab/rerank_server.py > /content/setup-logs/rerank.log 2>&1 &
  curl -s localhost:8094/v1/rerank -H 'Content-Type: application/json' \
       -d '{"query":"환불 기간","documents":["7일 이내 환불","배송비 3000원"]}'
"""

import os

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import CrossEncoder

MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
PORT = int(os.getenv("RERANK_PORT", "8094"))

model = CrossEncoder(MODEL, max_length=512)  # GPU 가 있으면 자동으로 GPU
app = FastAPI(title="colab rerank (jina 형식)")


class RerankRequest(BaseModel):
    query: str
    documents: list[str]
    top_n: int | None = None
    model: str | None = None


@app.post("/v1/rerank")
def rerank(req: RerankRequest) -> dict:
    if not req.documents:
        return {"model": MODEL, "results": []}
    scores = model.predict([(req.query, d) for d in req.documents]).tolist()
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[: req.top_n or len(scores)]
    return {"model": MODEL, "results": [{"index": i, "relevance_score": float(scores[i])} for i in order]}


@app.get("/health")
def health() -> dict:
    return {"status": "UP", "model": MODEL}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
