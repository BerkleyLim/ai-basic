# 1-2. LLM · Ollama · LangChain 구분하기

> [← 개념 목록](README.md) · [← 모델 서빙과 자체 LLM](01-1-model-serving.md) · [토큰 →](02-token.md)

> 자주 헷갈리는 것: "Ollama 랑 LangChain 은 같은 LLM 인가?" → **아니다. 셋 다 다른 층이다.**

```mermaid
flowchart LR
    subgraph A["우리 앱"]
        LC["LangChain<br/>(또는 직접 구현,<br/>Spring AI)"]
    end
    LC -- "HTTP 호출" --> OL["Ollama / vLLM<br/>(서빙 서버)"]
    OL -- "모델 실행" --> M["LLM<br/>qwen2.5:7b"]
```

| | 정체 | 답을 만드나? | 비유 |
| --- | --- | --- | --- |
| LLM (qwen2.5, Claude, GPT) | 모델 | **예** | WAR (비즈니스 로직) |
| Ollama, vLLM | 모델을 띄우는 서버 | 아니오 | Tomcat |
| LangChain, LlamaIndex, Spring AI | 앱 쪽 호출 라이브러리 | 아니오 | Spring Framework, JdbcTemplate |

- LangChain 코드가 Ollama 서버를 부르고, Ollama 가 qwen 모델을 돌린다 → **같이 쓰는 것**이지 고르는 게 아니다.
- 이 저장소에서 LangChain 자리는 지금 **직접 짠 코드** (`LlmClient`, 툴 루프) 가 맡고 있다.
- ✅ 같은 툴 호출을 직접 구현 vs LangChain 으로 돌려 비교: [LangChain 문서](../docs/langchain.md)

---

[← 개념 목록](README.md) · [← 모델 서빙과 자체 LLM](01-1-model-serving.md) · [토큰 →](02-token.md)
