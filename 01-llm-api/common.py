"""예제 공통 설정: 클라이언트, 모델, 요청 기본값."""

import anthropic
from dotenv import load_dotenv

load_dotenv()  # 저장소 루트의 .env 에서 ANTHROPIC_API_KEY 로드

MODEL = "claude-opus-5-5"

# 모든 요청에 공통으로 붙이는 옵션
# - effort: 답변 깊이/토큰 사용량 조절 (low | medium | high | xhigh | max)
# - fallbacks: 안전 분류기가 요청을 거절(refusal)하면 서버가 다른 모델로 자동 재시도
DEFAULTS = {
    "model": MODEL,
    "output_config": {"effort": "low"},
    "betas": ["server-side-fallback-2026-07-01"],
    "fallbacks": "default",
}

client = anthropic.Anthropic()
async_client = anthropic.AsyncAnthropic()
