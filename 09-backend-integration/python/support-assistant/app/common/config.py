"""앱 설정 (Spring 의 application.yml + @ConfigurationProperties).

환경변수만 읽는다 (.env 파일은 읽지 않는다 — 자체 LLM 은 키가 필요 없다).
기본값은 Spring 완성본과 같다. 포트만 다르다 (Spring 8090, Node 8091, Python 8092).
"""

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    # 루트 docker-compose.yml 의 PostgreSQL (:5433). Spring 과 같은 DB, 스키마만 support_py 로 분리
    database_url: str
    # 자체 LLM: OpenAI 호환 API (개발 Ollama :11434/v1, 운영 vLLM :8000/v1 — base_url 만 바꾼다)
    llm_base_url: str
    llm_api_key: str          # vLLM 을 --api-key 로 띄웠을 때만
    llm_model: str
    llm_max_tokens: int
    llm_timeout: float        # 생성 대기 (초). 연결 타임아웃은 5초 별도


@lru_cache  # 한 번만 만든다 = 싱글톤 Bean
def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv("DATABASE_URL", "postgresql://ai:ai@localhost:5433/ai_basic"),
        llm_base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
        llm_api_key=os.getenv("LOCAL_LLM_API_KEY", ""),
        llm_model=os.getenv("LOCAL_LLM_MODEL", "qwen2.5:7b"),
        llm_max_tokens=int(os.getenv("LOCAL_LLM_MAX_TOKENS", "2048")),
        llm_timeout=float(os.getenv("LOCAL_LLM_TIMEOUT", "120")),
    )
