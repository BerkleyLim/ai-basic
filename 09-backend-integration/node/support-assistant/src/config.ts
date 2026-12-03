/**
 * 설정 한 곳 (= Spring 의 application.yml + @ConfigurationProperties).
 *
 * 값은 환경 변수에서 읽고, 없으면 기본값. `${LOCAL_LLM_MODEL:qwen2.5:7b}` 와 같은 뜻이다.
 * .env 파일은 읽지 않는다 (비밀값은 실행 환경에서 주입).
 */
export interface AppConfig {
  port: number;
  databaseUrl: string;
  ai: {
    provider: string;
    local: {
      baseUrl: string;
      apiKey: string;
      model: string;
      maxTokens: number;
      /** 생성 대기 최대 시간. 스트리밍은 "조각 사이 최대 대기" 로 쓴다. */
      timeoutMs: number;
    };
  };
  /** step06: 임베딩 서버 (문서 등록·검색 공통). LLM 과 따로 설정 → 임베딩만 다른 서버로 뺄 수 있다 */
  embedding: {
    baseUrl: string;
    apiKey: string;
    model: string;
    /** 벡터 차원. document_chunk.embedding vector(1024) 와 같아야 한다 */
    dims: number;
    timeoutMs: number;
  };
  /** step08: 가드레일·관련성 문턱 */
  guard: {
    /** 고객용 검색 결과의 벡터 유사도 최고값이 이보다 낮으면 LLM 을 안 부른다 (06 MIN_SIMILARITY) */
    minSimilarity: number;
    /** LLM 에 보낸 user 메시지를 로그로 (마스킹 확인용, 기본 끔. 운영에서는 끈다 — 문의 원문이 로그에 남는다) */
    logPrompts: boolean;
  };
  /** step09: readiness 검사 하나의 최대 시간 (기본 3초) */
  healthTimeoutMs: number;
}

function num(value: string | undefined, fallback: number): number {
  const n = Number(value);
  return Number.isFinite(n) && n > 0 ? n : fallback;
}

export function loadConfig(env: NodeJS.ProcessEnv = process.env): AppConfig {
  return {
    port: num(env.PORT, 8091), // Spring 8090, Python 8092 와 겹치지 않게
    databaseUrl: env.DATABASE_URL ?? 'postgres://ai:ai@localhost:5433/ai_basic',
    ai: {
      provider: env.AI_PROVIDER ?? 'local',
      local: {
        // 개발: Ollama http://localhost:11434/v1 · 운영: vLLM http://<gpu-server>:8000/v1
        baseUrl: env.LOCAL_LLM_BASE_URL ?? 'http://localhost:11434/v1',
        apiKey: env.LOCAL_LLM_API_KEY ?? '', // vLLM 을 --api-key 로 띄웠을 때만
        model: env.LOCAL_LLM_MODEL ?? 'qwen2.5:7b',
        maxTokens: num(env.LOCAL_LLM_MAX_TOKENS, 2048),
        timeoutMs: num(env.LOCAL_LLM_TIMEOUT_MS, 120_000),
      },
    },
    embedding: {
      // 개발: Ollama 의 bge-m3 (ollama pull bge-m3) · 운영: vLLM/TEI 임베딩 서버
      baseUrl: env.EMBEDDING_BASE_URL ?? 'http://localhost:11434/v1',
      apiKey: env.EMBEDDING_API_KEY ?? '',
      model: env.EMBEDDING_MODEL ?? 'bge-m3',
      dims: num(env.EMBEDDING_DIMS, 1024),
      timeoutMs: num(env.EMBEDDING_TIMEOUT_MS, 120_000),
    },
    guard: {
      minSimilarity: num(env.RAG_MIN_SIMILARITY, 0.55),
      logPrompts: env.LOG_LLM_PROMPT === 'true',
    },
    healthTimeoutMs: num(env.HEALTH_TIMEOUT_MS, 3_000),
  };
}
