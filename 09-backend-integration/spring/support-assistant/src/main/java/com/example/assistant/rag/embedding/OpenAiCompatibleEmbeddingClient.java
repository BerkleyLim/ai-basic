package com.example.assistant.rag.embedding;

import com.example.assistant.rag.RagProperties;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * 자체 임베딩 서버 클라이언트 (step06). OpenAI 호환 API:
 *
 *   POST {base-url}/embeddings   {"model": "bge-m3", "input": ["문장1", "문장2", ...]}
 *   ← {"data": [{"index": 0, "embedding": [0.01, ...]}, ...]}
 *
 * Ollama, vLLM, TEI 모두 이 모양을 제공한다 → base-url 만 바꿔 교체 (OpenAiCompatibleLlmClient 와 같은 방식).
 * 타임아웃: 연결 5초(서버가 죽었으면 빨리 실패) / 응답 대기는 설정(기본 120초, 배치가 크면 오래 걸림).
 */
@Slf4j
public class OpenAiCompatibleEmbeddingClient implements EmbeddingClient {

    private final RestClient restClient;
    private final RagProperties.Embedding props;

    public OpenAiCompatibleEmbeddingClient(RagProperties.Embedding props) {
        this.props = props;
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(props.timeout());

        RestClient.Builder builder = RestClient.builder()
                .baseUrl(props.baseUrl())
                .requestFactory(factory);
        if (props.apiKey() != null && !props.apiKey().isBlank()) {
            builder.defaultHeader("Authorization", "Bearer " + props.apiKey());
        }
        this.restClient = builder.build();
    }

    @Override
    public List<float[]> embed(List<String> texts) {
        if (texts.isEmpty()) {
            return List.of();
        }
        long started = System.currentTimeMillis();
        EmbeddingResponse response;
        try {
            response = restClient.post()
                    .uri("/embeddings")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(new EmbeddingRequest(props.model(), texts))
                    .retrieve()
                    .body(EmbeddingResponse.class);
        } catch (ResourceAccessException e) {
            throw new EmbeddingUnavailableException(unavailableMessage(e), e);
        } catch (RestClientResponseException e) {
            throw new EmbeddingServerException(e.getStatusCode().value(), e.getResponseBodyAsString(), e);
        }

        if (response == null || response.data() == null || response.data().size() != texts.size()) {
            throw new EmbeddingServerException(502, "임베딩 응답 개수가 입력(%d)과 다릅니다: %s"
                    .formatted(texts.size(), response == null || response.data() == null ? "null" : response.data().size()), null);
        }

        // 순서 보장: index 로 정렬 (서버가 순서대로 준다는 보장은 문서에 없다)
        List<Data> data = new ArrayList<>(response.data());
        data.sort(Comparator.comparingInt(Data::index));
        List<float[]> vectors = new ArrayList<>(data.size());
        for (Data d : data) {
            int actual = d.embedding() == null ? 0 : d.embedding().length;
            if (actual != props.dimensions()) {
                // 모델을 바꿨는데 테이블은 vector(1024) 인 사고 → DB 까지 가기 전에 멈춘다
                throw new EmbeddingDimensionMismatchException(props.model(), props.dimensions(), actual);
            }
            vectors.add(d.embedding());
        }

        log.info("embedding model={} count={} dims={} elapsedMs={}",
                props.model(), texts.size(), props.dimensions(), System.currentTimeMillis() - started);
        return vectors;
    }

    @Override
    public String model() {
        return props.model();
    }

    @Override
    public int dimensions() {
        return props.dimensions();
    }

    /** 시간 초과(서버는 살아 있음 → 부하) vs 연결 실패(서버 다운) 를 로그에서 바로 구분 (step04 교훈) */
    private String unavailableMessage(Exception e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof java.net.http.HttpTimeoutException) {
                return "임베딩 응답 시간 초과 (timeout=%ss, 서버는 살아 있음 → 부하·배치 크기 확인): %s"
                        .formatted(props.timeout().toSeconds(), props.baseUrl());
            }
        }
        return "임베딩 서버 연결 실패 (서버 다운·네트워크 확인): " + props.baseUrl();
    }

    // ---- OpenAI 호환 API 요청/응답 JSON (필요한 필드만) ----

    record EmbeddingRequest(String model, List<String> input) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record EmbeddingResponse(List<Data> data, String model) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record Data(int index, float[] embedding) {
    }
}
