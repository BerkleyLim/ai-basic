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
  };
}
