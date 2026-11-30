# 03. 임베딩 / 벡터 DB

> 목표: "의미로 검색한다"를 직접 해본다. RAG 의 핵심 부품.
> 선행: [개념 8~9](../00-concepts/README.md#8-임베딩-embedding), [AI 프로젝트 DB 노트](../docs/notes/ai-project-db.md)
> 상태: 📝 계획

## 핵심 개념

### 키워드 검색 vs 의미 검색

| 질문 | 문서 | 키워드 검색 (`LIKE`) | 의미 검색 (벡터) |
| --- | --- | --- | --- |
| "돈 돌려받고 싶어요" | "환불 규정 안내" | ❌ 겹치는 단어 없음 | ✅ 의미가 같음 |
| "배송 언제 와요" | "출고 후 2~3일 소요" | ❌ | ✅ |

### 흐름

```
[저장]  문장 → 임베딩 API → [0.12, -0.83, ...] → pgvector 컬럼에 INSERT
[검색]  질문 → 임베딩 API → 질문 벡터 → ORDER BY embedding <=> 질문벡터 LIMIT 5
```

### 꼭 알아야 할 것

- **문서와 질문은 같은 임베딩 모델**로 만들어야 한다. 모델을 바꾸면 전부 다시 임베딩.
- 벡터 차원 수(예: 1024)는 모델이 정한다 → 테이블의 `vector(1024)` 와 일치해야 함.
- Anthropic 은 임베딩 API 를 제공하지 않는다 → Voyage AI, OpenAI, 또는 오픈소스 모델(bge-m3 등, 한국어 지원 확인) 중 선택.
- 인덱스(HNSW)가 없으면 전체 스캔 → 데이터가 늘면 느려진다.

## 실습 계획

| 파일 | 내용 |
| --- | --- |
| `docker-compose.yml` | PostgreSQL + pgvector 컨테이너 |
| `01_embedding.py` | 문장 → 벡터 변환, 벡터 모양 확인 |
| `02_similarity.py` | numpy 로 코사인 유사도 직접 계산 (원리 이해) |
| `03_pgvector.py` | 테이블 생성 → 문장 100개 저장 → SQL 로 유사 문장 검색 |
| `schema.sql` | `rag.documents`, `rag.chunks` 스키마 (노트 기반) |

## 체크리스트

- [ ] 의미가 비슷한 문장의 유사도가 높게 나오는 것을 숫자로 확인
- [ ] pgvector 에 저장하고 `<=>` 연산자로 검색
- [ ] HNSW 인덱스 유무에 따른 실행 계획(`EXPLAIN`) 차이 확인
- [ ] pgvector vs Qdrant 선택 기준 설명 가능

## 다음 단계

→ [04. RAG](../04-rag/README.md)
