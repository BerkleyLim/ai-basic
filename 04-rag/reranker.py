"""리랭커 클라이언트 — 하이브리드 검색 후보를 cross-encoder 로 다시 줄 세운다. (Spring 으로 치면 RestClient 로 부르는 외부 서비스 어댑터)

리랭커(reranker) = 질문과 조각을 **한 쌍으로 같이** 읽고 "얼마나 답이 되나" 점수를 내는 모델 (cross-encoder).
- 임베딩(bi-encoder) 은 질문·조각을 **따로** 벡터로 만들어 비교 → 빠르고 미리 계산 가능, 대신 거칠다
- 리랭커는 쌍마다 모델을 돌림 → 정확, 대신 느려서 **상위 후보 10~50개에만** 쓴다
흐름: 하이브리드 검색 k=10 (넓게) → 리랭커 → 상위 4개 (좁게) → LLM

Ollama 0.40.19 에는 rerank API 가 없다 (`/api/rerank`, `/v1/rerank` 404 확인, 2026-12-05).
그래서 리랭커는 **별도 서버**로 띄운다. 셋 다 HTTP API 라 base_url 만 바꾸면 된다 (= JDBC 드라이버 교체):

    RERANK_API=jina   vLLM       vllm serve BAAI/bge-reranker-v2-m3          → POST /v1/rerank
    RERANK_API=jina   llama.cpp  llama-server -m bge-reranker-v2-m3-Q8_0.gguf --reranking  → POST /v1/rerank
    RERANK_API=tei    TEI        docker run ghcr.io/huggingface/text-embeddings-inference --model-id BAAI/bge-reranker-v2-m3 → POST /rerank

요청·응답 모양 (jina = Jina/Cohere 호환, vLLM·llama.cpp 공통):
    {"model", "query", "documents": [..], "top_n"} → {"results": [{"index", "relevance_score"}]}
TEI:
    {"query", "texts": [..]}                     → [{"index", "score"}]
"""

import math
import os
from dataclasses import replace

import httpx
from dotenv import load_dotenv

from retriever import Hit

load_dotenv()

RERANK_BASE_URL = os.getenv("RERANK_BASE_URL", "http://localhost:8094")
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
RERANK_API = os.getenv("RERANK_API", "jina")  # jina | tei
RERANK_TIMEOUT = float(os.getenv("RERANK_TIMEOUT", "30"))


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def rerank_scores(query: str, texts: list[str]) -> list[float]:
    """texts 와 같은 순서로 0~1 점수를 돌려준다.
    서버마다 점수 모양이 다르다: vLLM·TEI 는 보통 0~1(sigmoid 적용), llama.cpp 는 원점수(logit, 음수 가능).
    0~1 밖 값이 하나라도 있으면 원점수로 보고 sigmoid 를 씌워 **같은 단위**로 맞춘다 → 게이트 기준값을 서버와 무관하게."""
    if not texts:
        return []
    if RERANK_API == "tei":
        r = httpx.post(f"{RERANK_BASE_URL}/rerank", json={"query": query, "texts": texts}, timeout=RERANK_TIMEOUT)
        r.raise_for_status()
        pairs = [(x["index"], x["score"]) for x in r.json()]
    else:
        body = {"model": RERANK_MODEL, "query": query, "documents": texts, "top_n": len(texts)}
        r = httpx.post(f"{RERANK_BASE_URL}/v1/rerank", json=body, timeout=RERANK_TIMEOUT)
        r.raise_for_status()
        pairs = [(x["index"], x["relevance_score"]) for x in r.json()["results"]]

    scores = [0.0] * len(texts)
    for i, s in pairs:
        scores[i] = s
    if any(s < 0 or s > 1 for s in scores):
        scores = [_sigmoid(s) for s in scores]
    return scores


def rerank(query: str, hits: list[Hit], k: int = 4) -> list[Hit]:
    """후보 hits 를 리랭커 점수로 다시 정렬해 상위 k 개. score 는 리랭커 점수(0~1)로 바뀐다.
    권한 필터는 이미 검색 SQL 에서 끝났다 → 리랭커에는 볼 수 있는 조각만 들어온다."""
    scores = rerank_scores(query, [h.content for h in hits])
    ranked = sorted((replace(h, score=s) for h, s in zip(hits, scores)), key=lambda h: h.score, reverse=True)
    return ranked[:k]


def rerank_or_fallback(query: str, hits: list[Hit], k: int = 4) -> tuple[list[Hit], bool]:
    """운영용: 리랭커가 죽거나 느리면 **하이브리드 순서 그대로** 상위 k 개 (기능 저하, 장애 아님).
    리랭커는 품질을 올리는 부품이지 필수 부품이 아니다 → readiness 는 200 + degraded (09 step 의 LLM·임베딩과 같은 원칙).
    돌려주는 bool = 리랭커를 실제로 썼는지 (로그·메트릭 라벨로)."""
    try:
        return rerank(query, hits, k), True
    except (httpx.HTTPError, KeyError, ValueError):
        return hits[:k], False


def is_up() -> bool:
    """리랭커 서버가 떠 있나 (readiness 용). 짧은 실제 요청 하나로 확인한다."""
    try:
        rerank_scores("ping", ["pong"])
        return True
    except (httpx.HTTPError, KeyError, ValueError):
        return False
