# 03. 임베딩 / 벡터 DB

> 목표: "의미로 검색한다" 를 직접 해 본다. RAG 의 핵심 부품. **임베딩 모델도 자체 서버에서** (bge-m3, Ollama).
> 선행: [개념 8~9](../00-concepts/README.md#8-임베딩-embedding), [AI 프로젝트 DB 노트](../docs/notes/ai-project-db.md), [Ollama 가이드](../docs/ollama.md)
> 상태: ✅ 예제 + 실습 (2026-12-02) · bge-m3 + pgvector 로 실행 확인

## 전체 그림

```mermaid
flowchart LR
    subgraph SAVE["[저장] 미리, 한 번 (문서 등록)"]
        F["FAQ 22건<br/>faq_data.py"] --> E1["임베딩<br/>bge-m3 (Ollama)"]
        E1 --> DB[("PostgreSQL + pgvector<br/>rag.documents / rag.chunks<br/>vector(1024) + HNSW")]
    end
    subgraph SEARCH["[검색] 요청마다"]
        Q["질문<br/>'돈 돌려받으려면…'"] --> E2["질문만 임베딩"]
        E2 --> SQL["ORDER BY embedding <=> 질문벡터<br/>WHERE access_role = ANY(권한)<br/>LIMIT 3"]
        SQL --> DB
        DB --> R["비슷한 FAQ 3건 + 출처"]
    end
```

## 핵심 개념

### 키워드 검색 vs 의미 검색

| 질문 | FAQ | 키워드 (`LIKE`) | 의미 (벡터) |
| --- | --- | --- | --- |
| "상자 열어보니 깨져 있었어요" | "상품 불량 교환: 파손되었거나…" | ❌ 겹치는 단어 없음 | ✅ 1등 |
| "로그인하려는데 계속 막혀요" | "로그인 오류: 5회 틀리면 잠김…" | ❌ ("로그인하려는데" ≠ "로그인") | ✅ 1등 |

→ 실측: 테스트 질문 10개에서 **의미 검색 top3 10/10, 키워드 검색 top3 1/10** (아래 결과).

### 꼭 알아야 할 것

| 개념 | 뜻 | 비유 |
| --- | --- | --- |
| 임베딩 | 문장 → 고정 길이 숫자 배열. bge-m3 는 1024개 | 문장의 "의미 좌표" |
| 임베딩 모델 | 채팅 LLM 과 **다른 모델**. 답을 만들지 않고 벡터만 준다 | 인덱스 키 생성기 |
| 코사인 유사도 / 거리 | 방향이 같은 정도 (1 = 같음). pgvector `<=>` 는 **거리 = 1 − 유사도** | |
| 정규화 | 벡터 길이를 1 로 맞춤 → 유사도 = 내적. bge-m3 는 이미 정규화돼서 나온다 | |
| HNSW 인덱스 | 근사 최근접 검색 인덱스. 없으면 전체 행과 거리 계산 | B-Tree 인덱스의 벡터 버전 |
| 권한 필터 | `WHERE access_role = ANY(...)` 로 **검색 단계에서** 제외 | 노트 원칙: 프롬프트로 막지 않는다 |

- **문서와 질문은 같은 임베딩 모델**로. 모델을 바꾸면 저장된 벡터를 전부 다시 만든다 → 그래서 `embedding_model` 컬럼에 모델 이름을 같이 저장한다.
- 벡터 차원(1024)은 모델이 정한다 → 테이블 `vector(1024)` 와 같아야 한다.
- 임베딩도 OpenAI 호환 API (`POST /v1/embeddings`) 로 부른다 → 운영에서 Ollama 를 vLLM / TEI 로 바꿔도 코드는 그대로.

## 실습 시나리오 (노트 인용)

> 등록 시 본문을 조각으로 나누고 임베딩을 만들어 `rag.chunks` 에 저장
> 이후 질문이 들어오면 **질문만 임베딩**해서 이미 저장해 둔 문서 조각과 비교
> — [노트: 문서 등록은 별도](../docs/notes/rag-support-assistant.md#문서-등록은-별도)

FAQ 22건 (환불·배송·교환·계정·결제·주문 + **내부 전용 2건**: 보상 기준, 환불 예외). 03 에서는 FAQ 1건 = 조각 1개. 문서를 조각으로 나누기(청킹)는 04 에서.

## 파일

| 파일 | 내용 |
| --- | --- |
| [`common.py`](common.py) | 임베딩 클라이언트(OpenAI 호환 → Ollama), `embed()`, DB 주소 (= `@Configuration`) |
| [`faq_data.py`](faq_data.py) | FAQ 22건 + 테스트 질문 10개 (FAQ 와 단어가 안 겹치는 고객 말투) |
| [`01_embedding.py`](01_embedding.py) | 문장 → 1024차원 벡터, 배치, 정규화 확인 |
| [`02_similarity.py`](02_similarity.py) | numpy 로 코사인 유사도 직접 계산, 키워드 겹침과 비교, Top 3 |
| [`schema.sql`](schema.sql) | `rag.documents` / `rag.chunks` (`vector(1024)`, `embedding_model`), HNSW 인덱스 |
| [`03_pgvector.py`](03_pgvector.py) | 적재 → SQL 검색 → 테스트 10개 정확도 → 권한 필터 → `EXPLAIN` |

## 실행

```bash
ollama pull bge-m3                       # 처음 한 번 (1.2GB, MIT)
docker compose up -d --wait              # pgvector :5433
conda activate ai-basic

python 03-embedding-vectordb/01_embedding.py
python 03-embedding-vectordb/02_similarity.py
python 03-embedding-vectordb/03_pgvector.py

# DB 에서 직접 보기
docker exec -it ai-basic-postgres psql -U ai -d ai_basic -c "SELECT d.id, d.title, d.access_role, c.embedding_model FROM rag.documents d JOIN rag.chunks c ON c.document_id = d.id LIMIT 5"
```

## 실습 (`practice/`) — 내가 직접 입력해서 만들기

| 순서 | 실습 | 할 일 | 정답본 |
| --- | --- | --- | --- |
| 1 | [`ex01_similarity.py`](practice/ex01_similarity.py) | 코사인 유사도 함수, FAQ 전체와 비교해 Top 3 (numpy, DB 없이) | `solutions/ex01_similarity.py` |
| 2 | [`ex02_pgvector_search.py`](practice/ex02_pgvector_search.py) | 검색 SQL 직접 쓰기 (JOIN + **권한 필터** + `<=>` 정렬) | `solutions/ex02_pgvector_search.py` |
| 3 | [`ex03_search_eval.py`](practice/ex03_search_eval.py) | 나만의 테스트 질문 5개+ → top1 / top3 적중률 (작은 평가셋) | `solutions/ex03_search_eval.py` |

```bash
python 03-embedding-vectordb/03_pgvector.py                      # 먼저 FAQ 적재 (ex02, ex03 용)
python 03-embedding-vectordb/practice/ex01_similarity.py
python 03-embedding-vectordb/practice/ex02_pgvector_search.py
python 03-embedding-vectordb/practice/ex03_search_eval.py
```

## 실제로 돌려본 결과 (2026-12-02, M2 24GB, bge-m3, PC 부하 높은 상태)

| 무엇 | 결과 |
| --- | --- |
| 벡터 | 1024차원, 길이(norm) 1.0000 (정규화됨) |
| 첫 임베딩 호출 | 53초 (모델 로딩 + PC 부하), 이후 3문장 배치 2.9초, FAQ 22건 배치 8.8초 |
| 뜻 같음·단어 다름 / 단어 비슷·뜻 다름 / 무관 | 0.785 / 0.742 / 0.486 |
| 테스트 질문 10개 | **의미 top1 7/10, top3 10/10** · 키워드 top3 1/10 |
| 권한 필터 ("2주 늦으면 보상 얼마") | `agent`: 보상 기준 안 나옴 · `agent+admin`: **보상 기준 (내부) 1등** |
| `EXPLAIN` | 22건이라 기본은 Seq Scan(전체 스캔이 더 쌈) · `enable_seqscan=off` 면 `Index Scan using chunks_embedding_hnsw` |
| 실습 ex03 정답본 | 6문항 top1 83% — "배송비 얼마예요?" ❌ |

## 관찰한 것 (운영에 중요)

1. **유사도 숫자는 절대값보다 순위.** 무관한 문장도 0 이 아니라 0.49, 단어만 비슷한 문장이 0.74 로 정답(0.785)과 가깝다. "0.7 넘으면 관련" 같은 기준(threshold)은 **실제 데이터로** 정해야 한다.
2. **top1 은 헷갈려도 top3 에는 들어온다.** "돈 돌려받으려면 며칠 안에" → 1등이 '환불 처리 기간', 2등이 정답 '환불 가능 기간'. 둘 다 LLM 에 넘기면 LLM 이 골라 쓴다 → RAG 에서 k=3~5 를 넘기는 이유.
3. **문서에 없는 건 못 찾는다.** "배송비 얼마예요?" 는 배송비만 다룬 FAQ 가 없어서 엉뚱한 결과. 검색 품질의 상당 부분은 **문서 품질**이다 → 못 찾은 질문을 모아 FAQ 를 보강하는 것도 운영 업무.
4. **권한은 SQL 에서.** 내부 문서는 `agent` 권한 검색 후보에서 아예 빠진다. LLM 에게 "내부 문서는 말하지 마" 라고 하는 방식은 뚫린다.
5. **작은 테이블은 인덱스를 안 쓴다.** 22건은 전체 스캔이 더 싸서 플래너가 Seq Scan 을 고른다. 수만 건 이상에서 HNSW 가 효과. (`EXPLAIN` 의 `rows=560` 은 통계가 없어서 나온 추정치 → `ANALYZE rag.chunks` 후 다시 보기)
6. **임베딩 모델 교체 = 전체 재적재.** 그래서 `embedding_model` 컬럼을 둔다. 07 운영의 "모델 교체" 절차에 포함.

## 체크리스트

- [x] 의미가 비슷한 문장의 유사도가 높게 나오는 것을 숫자로 확인
- [x] pgvector 에 저장하고 `<=>` 연산자로 검색, 권한 필터를 SQL 에서
- [x] HNSW 인덱스와 실행 계획(`EXPLAIN`) 확인
- [ ] 실습 ex01~03 직접 풀기
- [ ] pgvector vs Qdrant 선택 기준 설명 ([DB 노트](../docs/notes/ai-project-db.md))

## 다음 단계

→ [04. RAG](../04-rag/README.md): 문서를 조각으로 나누기(청킹) → 검색 → LLM 에 넣어 답변 + **출처는 백엔드가** 붙이기
