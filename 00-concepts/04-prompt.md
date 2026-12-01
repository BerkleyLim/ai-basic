# 4. 프롬프트 / System 프롬프트

> [← 개념 목록](README.md) · [← 컨텍스트 윈도우](03-context-window.md) · [할루시네이션 →](05-hallucination.md)

- **프롬프트**: LLM 에 보내는 입력 전체.
- **System 프롬프트**: "너는 어떤 역할이고 어떻게 답해야 한다" 같은 규칙. 사용자 메시지보다 앞에 고정으로 붙는다.
- **User / Assistant 메시지**: 사용자 발화와 LLM 응답. 이 둘이 번갈아 쌓이는 게 대화 기록.

```python
system="너는 고객지원 상담원을 돕는 어시스턴트야."
messages=[
    {"role": "user", "content": "환불 규정 알려줘"},
    {"role": "assistant", "content": "구매 후 7일 이내..."},
    {"role": "user", "content": "그럼 8일째면?"},   # ← 이전 대화를 같이 보내야 문맥을 안다
]
```

---

[← 개념 목록](README.md) · [← 컨텍스트 윈도우](03-context-window.md) · [할루시네이션 →](05-hallucination.md)
