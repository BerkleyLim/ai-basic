"""3. 구조화 출력: 자유 텍스트 대신 스키마에 맞는 JSON 받기.

개념
- LLM 답은 기본적으로 자유 텍스트 → 코드에서 쓰기 어렵다 (파싱 지옥).
- 구조화 출력: "이 형식(스키마)대로 답해" 를 API 수준에서 강제한다.
- Pydantic BaseModel = Java 의 DTO / record. 필드 타입까지 검증해 준다.
- 백엔드에서 LLM 결과를 DB 저장, 다른 API 전달, 화면 표시에 쓰려면 이 방식이 기본.

실행: uv run python 01-llm-api/03_structured.py
"""

from pydantic import BaseModel

from common import DEFAULTS, client


# 받고 싶은 응답 형식 (DTO)
class ErrorLogAnalysis(BaseModel):
    service: str
    severity: str  # low | medium | high | critical
    root_cause: str
    suggested_actions: list[str]


log = """
2026-11-30 10:12:03 ERROR order-api  HikariPool-1 - Connection is not available,
request timed out after 30000ms. Active: 20, Idle: 0, Waiting: 147
"""

# create 대신 parse: 응답을 지정한 클래스로 변환+검증까지 해준다
response = client.beta.messages.parse(
    **DEFAULTS,
    max_tokens=16000,
    messages=[{"role": "user", "content": f"다음 에러 로그를 분석해줘:\n{log}"}],
    output_format=ErrorLogAnalysis,  # ← 이 형식으로 답하도록 강제
)

result = response.parsed_output  # ErrorLogAnalysis 인스턴스 (dict 가 아니라 객체)
print("service :", result.service)
print("severity:", result.severity)
print()
print(result.model_dump_json(indent=2))  # 전체를 JSON 으로 (Jackson 의 writeValueAsString)
