"""3. 구조화 출력: 자유 텍스트 대신 스키마에 맞는 JSON 받기.

백엔드에서 LLM 결과를 DB 저장/API 응답으로 쓰려면 이 방식이 기본.
"""

from pydantic import BaseModel

from common import DEFAULTS, client


class ErrorLogAnalysis(BaseModel):
    service: str
    severity: str  # low | medium | high | critical
    root_cause: str
    suggested_actions: list[str]


log = """
2026-11-30 10:12:03 ERROR order-api  HikariPool-1 - Connection is not available,
request timed out after 30000ms. Active: 20, Idle: 0, Waiting: 147
"""

response = client.beta.messages.parse(
    **DEFAULTS,
    max_tokens=16000,
    messages=[{"role": "user", "content": f"다음 에러 로그를 분석해줘:\n{log}"}],
    output_format=ErrorLogAnalysis,
)

result = response.parsed_output  # 검증된 ErrorLogAnalysis 인스턴스
print(result.model_dump_json(indent=2))
