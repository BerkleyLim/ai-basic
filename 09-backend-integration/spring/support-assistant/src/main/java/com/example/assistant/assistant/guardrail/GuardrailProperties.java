package com.example.assistant.assistant.guardrail;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * application.yml 의 assistant.guardrail.* (step08)
 *
 * @param minSimilarity 관련성 문턱. 고객용(agent) 문서 중 <b>벡터 유사도 최고값</b>이 이보다 낮으면 LLM 을 부르지 않고 NOT_FOUND.
 *                      06 pipeline.py MIN_SIMILARITY = 0.55 (06 평가셋으로 정한 값. 임베딩 모델을 바꾸면 다시 정해야 한다)
 */
@ConfigurationProperties(prefix = "assistant.guardrail")
public record GuardrailProperties(double minSimilarity) {
}
