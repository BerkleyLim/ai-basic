"""문서 검색기 (step07, Spring 의 DocumentRetriever = Repository 자리).

    vector_search  : 의미 검색  — 1 - (embedding <=> 질문벡터)   (코사인 유사도, 클수록 가깝다)
    keyword_search : 키워드 검색 — to_tsquery('simple', '단어1 | 단어2') + ts_rank
    hybrid_search  : 둘을 RRF 로 합친다 (질문 임베딩은 1번만)
    search         : step08 — hybrid 결과 + **벡터 유사도 최고값** (관련성 문턱용. RRF 점수는 순위라 "얼마나 가까운지" 를 모른다)

원본: 04-rag/retriever.py — 앱이 저장소의 다른 폴더에 의존하지 않게 **import 하지 않고 다시 썼다**.

핵심 규칙 (DESIGN "옮길 때 꼭 지킬 것" 1): **권한 필터는 검색 SQL 안에서** (`WHERE d.access_role = ANY(roles)`).
프롬프트에 "내부 문서는 쓰지 마" 라고 부탁하는 게 아니라, 볼 수 없는 문서는 LLM 입력 후보에서 아예 빠진다.

연결: 임베딩(외부 호출)을 **먼저** 끝내고, 그다음 연결을 짧게 잡아 SELECT 두 번 → 닫는다 (조회만이라 트랜잭션 없음, autocommit).
"""

import logging
import time
from dataclasses import dataclass, replace

import psycopg

from app.ai.embedding_client import EmbeddingClient
from app.ai.errors import EmbeddingError
from app.common.db import Database
from app.common.errors import SearchUnavailableError
from app.rag.repository import to_pgvector

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    document_id: int
    title: str
    section: str
    source_uri: str
    content: str      # 머리말 포함 본문 → <document> 안에 넣는다
    score: float      # vector: 유사도(1-거리), keyword: ts_rank, hybrid: RRF 점수


_COLUMNS = "c.id AS chunk_id, d.id AS document_id, d.title, c.section, d.source_uri, c.content"

VECTOR_SQL = f"""
SELECT {_COLUMNS}, 1 - (c.embedding <=> %(q)s::vector) AS score
FROM support_py.document_chunk c JOIN support_py.document d ON d.id = c.document_id
WHERE d.access_role = ANY(%(roles)s)
ORDER BY c.embedding <=> %(q)s::vector
LIMIT %(k)s
"""

# tsquery 문자열도 **파라미터 바인딩** (%(tsq)s). 문자열 이어 붙이기로 SQL 을 만들면 문의 본문이 곧 SQL 이 된다 (SQL 인젝션)
KEYWORD_SQL = f"""
SELECT {_COLUMNS}, ts_rank(c.content_tsv, query) AS score
FROM support_py.document_chunk c JOIN support_py.document d ON d.id = c.document_id,
     to_tsquery('simple', %(tsq)s) AS query
WHERE d.access_role = ANY(%(roles)s) AND c.content_tsv @@ query
ORDER BY score DESC
LIMIT %(k)s
"""


# ---- 순수 함수 (단위 테스트 / 연습장 step07) ----

def keyword_words(query: str) -> list[str]:
    """검색어 → tsquery 에 넣을 단어들. 공백으로 나누고 → 양끝 ?.!,~ 제거 → 2글자 이상 & (하이픈 빼고) 글자/숫자만.
    'simple' 사전은 조사를 못 뗀다 ("환불은" ≠ "환불") → 한국어 키워드 검색의 한계. 그래서 벡터 검색과 합친다."""
    words = [w.strip("?.!,~") for w in query.split()]
    return [w for w in words if len(w) >= 2 and w.replace("-", "").isalnum()]


def rrf_merge(result_lists: list[list[Hit]], k: int = 4, rrf_k: int = 60) -> list[Hit]:
    """RRF (Reciprocal Rank Fusion): 점수가 아니라 **순위**로 합친다. score = Σ 1 / (rrf_k + 순위), 순위는 1부터.
    벡터 유사도(0~1)와 ts_rank 는 단위가 달라서 그냥 더하면 안 된다 → 순위만 쓰면 단위 문제가 없다.
    같은 조각(chunk_id)은 하나로 합치고, 점수 내림차순 상위 k. 동점이면 먼저 들어온 순서 (sorted 는 reverse 여도 안정 정렬)."""
    fused: dict[int, Hit] = {}
    for results in result_lists:
        for rank, hit in enumerate(results, start=1):
            prev = fused.get(hit.chunk_id)
            base = prev.score if prev else 0.0
            fused[hit.chunk_id] = replace(prev or hit, score=base + 1 / (rrf_k + rank))
    return sorted(fused.values(), key=lambda h: h.score, reverse=True)[:k]


@dataclass(frozen=True)
class SearchResult:
    """step08: 하이브리드 결과 + 같은 임베딩으로 구한 벡터 유사도 최고값 (볼 수 있는 조각이 없으면 None).
    벡터 검색은 '가장 가까운 것' 을 늘 돌려준다 → 0건 검사로는 범위 밖 질문(주식 등)을 못 거른다. 유사도 문턱으로 거른다."""
    hits: list[Hit]
    top_similarity: float | None


# ---- 검색기 ----

class Retriever:
    def __init__(self, db: Database, embedding: EmbeddingClient):
        self._db = db
        self._embedding = embedding

    def vector_search(self, conn: psycopg.Connection, query_vector: list[float], roles: list[str], k: int) -> list[Hit]:
        rows = conn.execute(VECTOR_SQL, {"q": to_pgvector(query_vector), "roles": roles, "k": k}).fetchall()
        return [Hit(**r) for r in rows]

    def keyword_search(self, conn: psycopg.Connection, query: str, roles: list[str], k: int) -> list[Hit]:
        words = keyword_words(query)
        if not words:
            return []
        rows = conn.execute(KEYWORD_SQL, {"tsq": " | ".join(words), "roles": roles, "k": k}).fetchall()
        return [Hit(**r) for r in rows]

    def hybrid_search(self, query: str, roles: list[str], k: int = 4, rrf_k: int = 60) -> list[Hit]:
        """질문 임베딩 1번 → vector(k*2) + keyword(k*2) → RRF 상위 k.
        임베딩·DB 어느 쪽이 실패해도 SearchUnavailableError (→ 503, stage="search"). 검색이 죽으면 초안도 못 만든다."""
        return self.search(query, roles, k, rrf_k).hits

    def search(self, query: str, roles: list[str], k: int = 4, rrf_k: int = 60) -> SearchResult:
        """hybrid_search 와 같고, 벡터 1위의 유사도를 같이 돌려준다 (vector SQL 은 거리순이라 첫 줄이 최고값).
        RRF 상위 k 에서 최고값을 고르면 안 된다: 두 목록 모두에 있는 조각들에 밀려 벡터 1위가 k 밖으로 빠질 수 있다."""
        started = time.perf_counter()
        try:
            vector = self._embedding.embed([query])[0]                  # 1. 외부 호출 (DB 연결 없이)
            with self._db.connection() as conn:                         # 2. 조회만, 짧게
                vector_hits = self.vector_search(conn, vector, roles, k * 2)
                keyword_hits = self.keyword_search(conn, query, roles, k * 2)
        except (EmbeddingError, psycopg.Error) as e:
            raise SearchUnavailableError(f"{type(e).__name__}: {e}") from e
        hits = rrf_merge([vector_hits, keyword_hits], k, rrf_k)
        top = vector_hits[0].score if vector_hits else None
        # step09: 검색어(= 가린 문의 본문)는 INFO 에서 뺐다 — 운영 로그에 문의 본문이 쌓이지 않게. 필요하면 DEBUG
        log.info("search roles=%s k=%d vector=%d keyword=%d result=%d topSimilarity=%s elapsedMs=%d",
                 roles, k, len(vector_hits), len(keyword_hits), len(hits),
                 f"{top:.3f}" if top is not None else None, (time.perf_counter() - started) * 1000)
        log.debug("search query=%r", query)
        return SearchResult(hits, top)
