# 6. 스트리밍 (Streaming)

> [← 개념 목록](README.md) · [← 할루시네이션](05-hallucination.md) · [구조화 출력 →](07-structured-output.md)

LLM 은 답변을 토큰 단위로 생성한다. 다 만들어질 때까지 기다리지 않고 **생성되는 대로 바로 받는 것**.

- 긴 답변도 사용자는 1초 안에 첫 글자를 본다 (ChatGPT 처럼 타이핑되는 효과).
- 백엔드에서는 SSE(Server-Sent Events) 나 chunked 응답으로 프론트에 흘려보낸다.

---

[← 개념 목록](README.md) · [← 할루시네이션](05-hallucination.md) · [구조화 출력 →](07-structured-output.md)
