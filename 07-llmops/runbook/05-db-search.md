# 05. DB · 검색 장애

**증상**: `/health` 의 `db: down`, 초안 요청 500, 또는 "관련 문서 없음" 만 나옴.

## 확인 순서

```bash
docker compose ps                                                     # 1. 컨테이너 상태 (healthy?)
docker exec ai-basic-postgres pg_isready -U ai -d ai_basic             # 2. 접속 가능?
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT count(*), count(DISTINCT embedding_model) FROM rag.chunks"
docker exec ai-basic-postgres psql -U ai -d ai_basic -c "SELECT count(*) FROM pg_stat_activity"   # 3. 연결 고갈?
curl -s localhost:11434/api/version                                   # 4. 임베딩 서버 (질문 임베딩이 안 되면 검색 불가)
```

| 원인 | 단서 | 조치 |
| --- | --- | --- |
| DB 컨테이너 다운 | `docker compose ps` Exit | `docker compose up -d --wait` |
| 연결 고갈 | 연결 수가 max_connections 근처 | 앱의 커넥션 풀 설정 (요청마다 연결 금지), 누수 확인 |
| 문서 없음 | chunks 0 | 적재 배치 재실행 |
| 임베딩 서버 다운 | 검색 단계에서 연결 오류 | [02 LLM 서버 장애](02-llm-down.md) 와 같은 절차 (같은 Ollama 를 쓴다) |
| 인덱스 문제 | 검색만 느림 | `EXPLAIN` 확인, `REINDEX INDEX rag.chunks_embedding_hnsw` |
