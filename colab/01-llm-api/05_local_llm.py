"""
05. 자체 LLM 호출 (Ollama / vLLM 의 OpenAI 호환 API)

배우는 것
- 사내 LLM 서버도 "HTTP API 하나" 다. Ollama(개발) / vLLM(운영) 모두 OpenAI 호환 API 를 제공한다.
- 그래서 openai 라이브러리의 base_url 만 사내 서버로 바꾸면 된다. (외부로 나가는 요청 없음)
- 응답 구조 비교: Claude 는 content 블록 + stop_reason, OpenAI 호환은 choices[0].message + finish_reason

준비
    brew install ollama && brew services start ollama
    ollama pull qwen2.5:7b

실행: python 01-llm-api/05_local_llm.py
"""

import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

BASE_URL = os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1")
MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b")

# api_key 는 Ollama 에선 아무 값이나 (필수 인자라 채움). vLLM 을 --api-key 로 띄웠다면 그 값.
client = OpenAI(base_url=BASE_URL, api_key=os.getenv("LOCAL_LLM_API_KEY") or "ollama")

started = time.perf_counter()
response = client.chat.completions.create(
    model=MODEL,
    max_tokens=1024,
    messages=[
        {"role": "system", "content": "너는 고객지원 상담원의 답변 초안을 작성하는 어시스턴트다. 정중한 한국어로 짧게 답한다."},
        {"role": "user", "content": "<ticket>주문한 지 10일 됐는데 환불 되나요?</ticket>"},
    ],
)
elapsed = time.perf_counter() - started

choice = response.choices[0]

# Claude 의 stop_reason 과 같은 역할: stop(정상) / length(잘림)
if choice.finish_reason == "length":
    print("⚠️ max_tokens 에 걸려 잘렸습니다")

print(choice.message.content)
print("-" * 40)
print(f"model={response.model} finish={choice.finish_reason}")
print(f"input_tokens={response.usage.prompt_tokens} output_tokens={response.usage.completion_tokens}")
print(f"elapsed={elapsed:.1f}s  (첫 호출은 모델을 메모리에 올리느라 더 느리다)")
