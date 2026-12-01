# 2. 토큰 (Token)

> [← 개념 목록](README.md) · [← LLM · Ollama · LangChain 구분](01-2-llm-ollama-langchain.md) · [컨텍스트 윈도우 →](03-context-window.md)

LLM 이 글자를 세는 단위. 단어도 글자도 아닌 "조각".

- 영어는 대략 1 단어 ≈ 1~1.3 토큰, 한국어는 같은 의미를 표현할 때 토큰을 더 쓰는 편.
- 외부 API: **비용 = 입력 토큰 + 출력 토큰** 으로 계산된다. (출력이 보통 몇 배 비쌈)
- 자체 LLM: 토큰당 요금은 없다. 대신 토큰이 많을수록 **느려지고 GPU 를 오래 쓴다** → 비용이 "GPU 용량" 으로 바뀐다.
- 코드에서는 Claude `usage.input_tokens / output_tokens`, OpenAI 호환 `usage.prompt_tokens / completion_tokens` 로 확인.
- ✅ 실측: 상담 문의 1건 = 입력 약 170 토큰, 출력 170 ~ 240 토큰.

> 비유: 클라우드의 "요청당 과금" 대신 **글자 조각당 과금**. 자체 LLM 에선 **글자 조각당 서버 시간**.

---

[← 개념 목록](README.md) · [← LLM · Ollama · LangChain 구분](01-2-llm-ollama-langchain.md) · [컨텍스트 윈도우 →](03-context-window.md)
