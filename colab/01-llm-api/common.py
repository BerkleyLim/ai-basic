"""예제 공통 설정: 클라이언트, 모델, 요청 기본값.

Spring 으로 치면 @Configuration 클래스. 모든 예제가 여기서 client 를 가져다 쓴다.
"""

import anthropic
from dotenv import load_dotenv

# .env 파일(저장소 루트)의 ANTHROPIC_API_KEY 를 환경변수로 올린다.
# 키를 코드에 직접 쓰지 않는 이유: 공개 저장소에 올라가면 바로 도용된다.
load_dotenv()

# 사용할 모델. 모델마다 성능/속도/가격이 다르다.
#   opus   : 가장 똑똑함, 비쌈
#   sonnet : 중간
#   haiku  : 빠르고 쌈 (분류, 요약 같은 단순 작업)
MODEL = "claude-opus-5-5"

# 모든 요청에 공통으로 붙이는 옵션
DEFAULTS = {
    "model": MODEL,
    # effort: 모델이 얼마나 깊게 생각할지 (low | medium | high | xhigh | max)
    #   높을수록 답이 좋아질 수 있지만 토큰(=비용)과 시간이 늘어난다. 연습용이라 low.
    "output_config": {"effort": "low"},
    # fallbacks: 안전 필터가 요청을 거절(refusal)하면, 서버가 다른 모델로 자동 재시도.
    #   이 옵션이 beta 기능이라 예제들이 client.messages 대신 client.beta.messages 를 쓴다.
    "betas": ["server-side-fallback-2026-07-01"],
    "fallbacks": "default",
}

# 동기 클라이언트: 일반 스크립트용 (호출하면 응답 올 때까지 기다림)
client = anthropic.Anthropic()

# 비동기 클라이언트: FastAPI 처럼 여러 요청을 동시에 처리하는 서버용 (await 로 호출)
async_client = anthropic.AsyncAnthropic()
