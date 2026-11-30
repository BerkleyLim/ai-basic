package com.example.assistant.ai.anthropic;

import com.anthropic.client.AnthropicClient;
import com.anthropic.models.messages.Message;
import com.anthropic.models.messages.MessageCreateParams;
import com.anthropic.models.messages.OutputConfig;
import com.anthropic.models.messages.StopReason;
import com.example.assistant.ai.AiProperties;
import com.example.assistant.ai.LlmClient;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

/**
 * Claude API 클라이언트 (비교용). step01 에서 AssistantService 안에 있던 호출 코드를 옮겨왔다.
 */
@Slf4j
@RequiredArgsConstructor
public class AnthropicLlmClient implements LlmClient {

    private final AnthropicClient client;
    private final AiProperties.Anthropic props;

    @Override
    public LlmResult generate(LlmRequest request) {
        long started = System.currentTimeMillis();
        MessageCreateParams params = MessageCreateParams.builder()
                .model(props.model())
                .maxTokens(props.maxTokens())
                .outputConfig(OutputConfig.builder().effort(OutputConfig.Effort.LOW).build())
                .system(request.system())
                .addUserMessage(request.userMessage())
                .build();

        Message response = client.messages().create(params);

        StringBuilder text = new StringBuilder();
        response.content().forEach(block -> block.text().ifPresent(t -> text.append(t.text())));

        StopReason stopReason = response.stopReason().orElse(null);
        log.info("llm provider=anthropic model={} in={} out={} stop={} elapsedMs={}",
                props.model(), response.usage().inputTokens(), response.usage().outputTokens(),
                stopReason, System.currentTimeMillis() - started);

        return new LlmResult(
                text.toString(),
                toFinishReason(stopReason),
                props.model(),
                response.usage().inputTokens(),
                response.usage().outputTokens()
        );
    }

    private static FinishReason toFinishReason(StopReason stopReason) {
        if (StopReason.END_TURN.equals(stopReason)) return FinishReason.STOP;
        if (StopReason.MAX_TOKENS.equals(stopReason)) return FinishReason.LENGTH;
        if (StopReason.REFUSAL.equals(stopReason)) return FinishReason.REFUSAL;
        return FinishReason.OTHER;
    }
}
