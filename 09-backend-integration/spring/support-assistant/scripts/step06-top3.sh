#!/usr/bin/env bash
# step06 확인용: 질문 하나를 임베딩해서 저장된 조각과 코사인 거리 top3 를 SQL 로 본다 (step07 검색 예고. 검색 API 는 아직 없음)
# 준비: docker compose up -d --wait, ollama pull bge-m3, POST /documents/sample 로 샘플 등록
# 실행: bash scripts/step06-top3.sh "비밀번호를 바꿨는데 로그인이 안 돼요"
set -euo pipefail
Q="${1:-비밀번호를 바꿨는데 로그인이 안 돼요}"
BASE="${EMBEDDING_BASE_URL:-http://localhost:11434/v1}"

# 1. 질문 임베딩 (문서와 같은 모델 bge-m3 — 다르면 거리가 의미 없다)
VEC=$(curl -s "$BASE/embeddings" -H 'Content-Type: application/json' \
  -d "$(python3 -c 'import json,sys; print(json.dumps({"model":"bge-m3","input":[sys.argv[1]]}))' "$Q")" \
  | python3 -c 'import json,sys; v=json.load(sys.stdin)["data"][0]["embedding"]; print("["+",".join(map(str,v))+"]")')

# 2. <=> = 코사인 거리 (0 에 가까울수록 비슷). hnsw 인덱스가 이 정렬을 빠르게 한다
docker exec -i ai-basic-postgres psql -U ai -d ai_basic -v q="$VEC" <<'SQL'
SELECT round((c.embedding <=> :'q'::vector)::numeric, 4) AS distance, d.title, c.section, d.access_role
  FROM support.document_chunk c JOIN support.document d ON d.id = c.document_id
 ORDER BY c.embedding <=> :'q'::vector
 LIMIT 3;
SQL
