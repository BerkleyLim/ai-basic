# LangChain 은 무엇인가 — Ollama, LLM 과 무엇이 다른가

> 목표: LLM · Ollama · LangChain 이 **각각 어느 층**인지 구분하고, LangChain 을 언제 쓰고 언제 안 쓰는지 판단한다.
> 실습: [`02-tool-calling-mcp/04_langchain_compare.py`](../02-tool-calling-mcp/04_langchain_compare.py) (직접 구현 `01_tool_loop.py` 와 비교)

## 한 줄 요약

**셋 다 다른 층이다. LLM 은 모델, Ollama 는 서버, LangChain 은 우리 앱 쪽 라이브러리.**

```mermaid
flowchart TB
    subgraph APP["우리 앱 (Python / Spring)"]
        CODE["업무 코드<br/>(상담 초안, 주문 조회)"]
        FW["LLM 호출 코드<br/>직접 구현: OpenAI SDK + 루프<br/>또는 프레임워크: LangChain / Spring AI"]
        CODE --> FW
    end
    FW -- "HTTP: OpenAI 호환 API" --> SRV["서빙 서버<br/>Ollama (개발) / vLLM (운영)"]
    SRV --> M["LLM 모델<br/>qwen2.5:7b"]
```

| 층 | 예 | 하는 일 | Java/Spring 로 치면 |
| --- | --- | --- | --- |
| **LLM (모델)** | qwen2.5:7b, Llama, Claude, GPT | 실제로 답을 만든다 | 비즈니스 로직이 든 **WAR** |
| **서빙 서버** | Ollama, vLLM | 모델을 메모리에 올려 HTTP API 로 연다 | **Tomcat** |
| **프레임워크 (라이브러리)** | LangChain, LlamaIndex, Spring AI, LangChain4j | 우리 앱에서 LLM 호출·툴·RAG 코드를 편하게 | **Spring Framework, JdbcTemplate** |

- **LangChain 은 LLM 이 아니다.** 답을 만들지 않는다. 어떤 LLM 이든 "부르는 코드" 를 줄여 줄 뿐이다.
- **Ollama 와 LangChain 은 경쟁 관계가 아니다.** LangChain 코드가 Ollama 서버를 부른다. 같이 쓴다.
- 클로드/GPT 같은 외부 LLM 도 LangChain 으로 부를 수 있다. 모델 연결 부분만 바뀐다.

## LangChain 이 대신 해 주는 것 — 직접 구현과 비교

같은 일 (문의·주문 조회 툴을 LLM 이 골라 쓰기) 을 두 방식으로 짜서 실제로 돌렸다.

| 할 일 | 직접 구현 (`01_tool_loop.py`) | LangChain (`04_langchain_compare.py`) |
| --- | --- | --- |
| 모델 연결 | `OpenAI(base_url=...)` | `ChatOpenAI(base_url=...)` |
| 툴 스키마 | JSON 스키마를 **손으로** 작성 | `@tool` 이 타입 힌트 + docstring 으로 생성 |
| 툴 이름 → 함수 연결 | `HANDLERS` 딕셔너리 | 자동 |
| tool_calls 루프 | `for turn ...` 직접 (약 20줄) | `create_agent(...)` 한 줄 |
| 반복 상한 | `MAX_TURNS = 5` | `recursion_limit` |
| 툴 에러 처리 | `try/except` 로 직접 | **기본은 앱이 죽음** → `ToolException` + `handle_tool_error=True` |
| 코드 양 (주석 포함) | 131줄 | 99줄 |
| 결과 (김민수 주문 질문) | ✅ 같은 툴, 같은 답 | ✅ 같은 툴, 같은 답 |

→ LangChain 은 **반복되는 배관 코드**를 줄여 준다. 대신 안에서 무슨 일이 일어나는지 **가려진다**.
그래서 이 저장소는 **먼저 직접 짜 보고 (01, 03), 그다음 LangChain 과 비교 (04)** 하는 순서로 간다.

## LangChain 생태계 용어

| 이름 | 무엇 |
| --- | --- |
| LangChain | 모델 연결, 툴, 프롬프트, RAG 부품 모음 |
| LangGraph | 에이전트 흐름을 그래프(상태 머신)로 짜는 도구. `create_agent` 가 내부에서 사용 |
| LangSmith | 실행 기록·평가를 보는 **외부 SaaS** (폐쇄망에선 쓰지 않음, 아래) |
| langchain-openai | OpenAI 호환 API 연결 → Ollama / vLLM 도 이걸로 |
| langchain-mcp-adapters | MCP 서버의 툴을 LangChain 툴로 가져오는 연결 부품 |

비슷한 것들: **LlamaIndex** (RAG 중심), **Spring AI** / **LangChain4j** (Java 쪽 LangChain 역할).

## 언제 쓰고 언제 안 쓰나

| 상황 | 추천 |
| --- | --- |
| 개념을 배우는 중 | **직접 구현** (무슨 일이 일어나는지 보여야 운영할 수 있다) |
| 빠르게 시제품, 여러 모델·벡터DB 를 바꿔 끼우며 실험 | LangChain 편함 |
| 운영 서비스, 동작을 정확히 통제해야 함 | 직접 구현이나 얇은 래퍼가 디버깅·장애 대응에 유리 |
| Java / Spring 백엔드 | LangChain(Python) 대신 **Spring AI** 또는 직접 구현 (이 저장소의 `LlmClient`) |

## 운영 관점에서 주의할 것 (이번에 직접 겪은 것)

1. **버전 변화가 빠르다.** LangChain 1.x 에서 API 가 크게 바뀌었다 (`create_agent`). 2024~2025년 블로그 예제(`AgentExecutor`, `initialize_agent`)는 대부분 그대로 안 돈다.
2. **의존성 충돌.** `langchain-mcp-adapters 0.3.2` 가 `mcp<2` 를 요구 → 우리가 쓰는 mcp 2.3 을 1.x 로 내려 버린다. 그래서 설치하지 않았다 (2026-12-01 기준). 폐쇄망 반입 전 `pip install --dry-run` 으로 충돌을 먼저 본다.
3. **기본 에러 처리.** 툴 예외가 나면 앱이 죽었다. 프레임워크를 써도 에러 설계는 직접 해야 한다.
4. **외부 전송.** `LANGSMITH_TRACING=true` 면 실행 기록(질문·답변 포함)이 외부 LangSmith 로 간다. 공공·폐쇄망에서는 **꺼져 있는지 확인**한다 (예제에 `assert` 로 넣어 둠).
5. 의존성이 많다 (설치 시 패키지 약 30개 추가) → 반입·보안 점검 대상이 늘어난다.

## 이 저장소의 결정

- Python 학습: 직접 구현이 기본, LangChain 은 비교용 (`04_langchain_compare.py`).
- Spring: 직접 구현한 `LlmClient` 로 진행. 실제 프로젝트에서는 Spring AI 를 검토 ([자체 LLM 문서](self-hosted-llm.md#spring-에서의-선택지)).
- 3주차 RAG 에서도 직접 구현 → LangChain(또는 LlamaIndex) 비교 순서로 간다.
