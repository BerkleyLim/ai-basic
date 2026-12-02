# 10. RAG (Retrieval-Augmented Generation)

> [← 개념 목록](README.md) · [← 벡터 유사도 / 벡터 DB](09-vector-db.md) · [Tool Calling →](11-tool-calling.md)

> ✅ 직접 해 봄 (2026-12-02): 자체 LLM + bge-m3 + pgvector 로 등록 → 하이브리드 검색 → 답변 + 출처 → [04 단계](../04-rag/README.md) (2025년 이후 달라진 점 표 포함)

**검색(Retrieval)으로 찾은 문서를 LLM 입력에 보태서(Augmented) 답을 생성(Generation)** 하는 방식.

```
[문서 등록 - 미리]
  문서 → 조각(청크)으로 분할 → 각 조각 임베딩 → 벡터 DB 저장

[질문 처리 - 요청마다]
  질문 → 임베딩 → 벡터 DB 에서 비슷한 조각 N개 검색
       → "다음 문서를 참고해서 답해: [조각들] 질문: ..." 를 LLM 에 전달
       → 답변 + 출처 반환
```

- LLM 을 재학습시키지 않고도 **우리 회사 문서로 답하게** 만드는 가장 현실적인 방법.
- 실무 설계 예시: [고객지원 문서검색 노트](../docs/notes/rag-support-assistant.md)

---

[← 개념 목록](README.md) · [← 벡터 유사도 / 벡터 DB](09-vector-db.md) · [Tool Calling →](11-tool-calling.md)
