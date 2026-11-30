# 04. RAG (Retrieval-Augmented Generation)

> 목표: "내 문서를 찾아서 답하는 API" 를 만든다.
> 선행: [03-embedding-vectordb](../03-embedding-vectordb/README.md), [개념 10](../00-concepts/README.md#10-rag-retrieval-augmented-generation)
> 설계 참고: [고객지원 문서검색 노트](../docs/notes/rag-support-assistant.md)
> 상태: 📝 계획

## 핵심 개념

### 두 개의 파이프라인

```mermaid
flowchart LR
    subgraph 등록[문서 등록 - 미리 / 비동기]
        D[PDF, Markdown] --> X[본문 추출] --> C[청킹] --> E1[임베딩] --> DB[(rag.chunks)]
    end
    subgraph 질문[질문 처리 - 요청마다]
        Q[질문] --> E2[임베딩] --> S[유사 청크 검색<br/>+ 권한 필터] --> L[LLM: 질문 + 청크] --> A[답변 + 출처]
    end
    DB -.-> S
```

### 품질을 좌우하는 것들

| 요소 | 설명 |
| --- | --- |
| **청킹** | 너무 크면 의미가 뭉개지고, 너무 작으면 문맥이 끊긴다. 보통 수백 토큰 + 약간 겹치게(overlap) |
| **검색 개수 (top-k)** | 너무 적으면 정답 누락, 너무 많으면 비용 증가 + 노이즈 |
| **하이브리드 검색** | 벡터(의미) + 키워드(정확한 용어, 상품코드 등) 결합 |
| **리랭킹** | 검색된 후보를 한 번 더 정밀하게 순서 매기기 |
| **프롬프트** | "문서에 근거해서만 답하고, 없으면 모른다고 해" |
| **출처** | LLM 이 아니라 **백엔드가** 실제 검색 결과로 붙인다 (할루시네이션 방지) |
| **권한** | LLM 지시가 아니라 **검색 SQL 의 WHERE** 로 (보안) |

## 실습 시나리오 (노트 인용)

> 백엔드에 **SupportAssistantService** 를 두고, **"문서 검색 → LLM 호출 → 답변과 출처 반환"** 을 묶는다.
> — [노트: 결론](../docs/notes/rag-support-assistant.md#결론)

노트의 이 구조를 Python 으로 먼저 만들고, Spring 프로젝트 step06~07 에 옮긴다.

## 실습 계획

| 파일 | 내용 |
| --- | --- |
| `ingest.py` | 문서 등록: 추출 → 청킹 → 임베딩 → 저장 |
| `retriever.py` | 질문 임베딩 → 권한 필터 포함 유사 청크 검색 |
| `app.py` | `POST /assistant/ask` → 답변 + 출처 |
| `sample_docs/` | 연습용 FAQ / 매뉴얼 (가상 데이터) |

## 체크리스트

- [ ] 문서 등록 → 질문 → 출처 포함 답변까지 end-to-end 동작
- [ ] 문서에 없는 질문에 "모른다"고 답하는지 확인
- [ ] 권한이 없는 문서가 검색 결과에 안 나오는지 확인
- [ ] 청크 크기를 바꿔보고 답변 품질 차이 관찰

## 다음 단계

→ [05. Agent](../05-agent/README.md)
