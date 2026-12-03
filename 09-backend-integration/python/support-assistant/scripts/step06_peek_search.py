"""step06 확인용: 질문 하나를 임베딩해서 코사인 거리 top3 조각을 찍는다 (step07 검색 예고. 검색 API 는 아직 없다).

배우는 것: 문서와 **같은 모델**로 질문을 임베딩 → `embedding <=> 질문::vector` (코사인 거리, 작을수록 가깝다)
실행 (support-assistant 폴더, 앱과 같은 환경변수):
    python -m scripts.step06_peek_search "비밀번호를 바꿨는데 로그인이 안 돼요"
먼저 POST /documents/sample 로 샘플을 등록해 둔다.
"""

import sys

from app.ai.openai_compatible_embedding import OpenAiCompatibleEmbeddingClient
from app.common.config import get_settings
from app.common.db import Database
from app.rag.repository import to_pgvector

SQL = """
SELECT d.title, c.section, d.access_role, round((c.embedding <=> %s::vector)::numeric, 4) AS distance
FROM support_py.document_chunk c JOIN support_py.document d ON d.id = c.document_id
ORDER BY c.embedding <=> %s::vector
LIMIT 3
"""


def main(question: str) -> None:
    settings = get_settings()
    embedding = OpenAiCompatibleEmbeddingClient(settings)
    vector = to_pgvector(embedding.embed([question])[0])      # 1. 임베딩 (DB 연결 없이)
    with Database(settings.database_url).connection() as conn:  # 2. 조회만
        rows = conn.execute(SQL, (vector, vector)).fetchall()
    print(f"질문: {question}  (모델 {embedding.model}, 권한 필터 없음 — step07 에서 SQL 로)")
    for i, r in enumerate(rows, 1):
        print(f"{i}. 거리 {r['distance']}  [{r['title']} > {r['section']}]  ({r['access_role']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "비밀번호를 바꿨는데 로그인이 안 돼요")
