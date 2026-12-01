# 7. 구조화 출력 (Structured Output)

> [← 개념 목록](README.md) · [← 스트리밍](06-streaming.md) · [임베딩 →](08-embedding.md)

LLM 답을 자유 텍스트가 아니라 **정해진 JSON 스키마**로 받는 것.

- 백엔드에서 결과를 DB 에 저장하거나 다른 API 로 넘기려면 필수.
- Python 에서는 Pydantic 모델(= Java 의 DTO)을 넘기면 그 형식으로 받는다.

> 비유: LLM 응답에 **DTO 를 강제**하는 것.

---

[← 개념 목록](README.md) · [← 스트리밍](06-streaming.md) · [임베딩 →](08-embedding.md)
