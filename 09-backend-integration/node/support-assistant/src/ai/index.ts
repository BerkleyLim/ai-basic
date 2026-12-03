import type { AppConfig } from '../config';
import type { EmbeddingClient } from './embeddingClient';
import type { LlmClient } from './llmClient';
import { OpenAiCompatibleEmbeddingClient } from './local/openAiCompatibleEmbeddingClient';
import { OpenAiCompatibleLlmClient } from './local/openAiCompatibleLlmClient';

/**
 * 설정으로 구현체를 고른다 (= @ConditionalOnProperty(name="ai.provider") 로 Bean 을 고르는 것).
 * 지금은 local(자체 LLM) 만 있다. Claude 비교용 구현체는 같은 인터페이스로 여기에 추가하면 된다.
 */
export function createLlmClient(config: AppConfig['ai']): LlmClient {
  switch (config.provider) {
    case 'local':
      return new OpenAiCompatibleLlmClient(config.local);
    default:
      throw new Error(`지원하지 않는 AI_PROVIDER: ${config.provider} (local 만 지원)`);
  }
}

/** step06: 임베딩 클라이언트. 지금은 OpenAI 호환(/v1/embeddings) 하나 — Ollama·vLLM·TEI 모두 이 규격 */
export function createEmbeddingClient(config: AppConfig['embedding']): EmbeddingClient {
  return new OpenAiCompatibleEmbeddingClient(config);
}
