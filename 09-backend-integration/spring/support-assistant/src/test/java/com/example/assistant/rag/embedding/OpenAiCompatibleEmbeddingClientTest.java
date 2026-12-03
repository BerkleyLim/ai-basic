package com.example.assistant.rag.embedding;

import com.example.assistant.rag.RagProperties;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** step06: 가짜 임베딩 서버(JDK HttpServer)로 — 실제 Ollama 없이 돈다. */
class OpenAiCompatibleEmbeddingClientTest {

    private HttpServer server;
    private final AtomicReference<String> lastRequest = new AtomicReference<>();

    /** 고정 응답을 주는 가짜 /v1/embeddings */
    private String fakeServer(int status, String responseJson) throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/embeddings", exchange -> {
            lastRequest.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] body = responseJson.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1";
    }

    @AfterEach
    void stop() {
        if (server != null) server.stop(0);
    }

    private static OpenAiCompatibleEmbeddingClient client(String baseUrl, int dims) {
        return new OpenAiCompatibleEmbeddingClient(
                new RagProperties.Embedding(baseUrl, "", "bge-m3", dims, Duration.ofSeconds(5)));
    }

    @Test
    void 여러_문장을_한번에_보내고_index_순서로_돌려준다() throws IOException {
        String url = fakeServer(200, """
                {"object":"list","model":"bge-m3","data":[
                  {"object":"embedding","index":1,"embedding":[0.4,0.5,0.6]},
                  {"object":"embedding","index":0,"embedding":[0.1,0.2,0.3]}]}""");

        List<float[]> vectors = client(url, 3).embed(List.of("환불", "배송"));

        assertThat(lastRequest.get()).contains("\"model\":\"bge-m3\"").contains("\"input\":[\"환불\",\"배송\"]");
        assertThat(vectors).hasSize(2);
        assertThat(vectors.get(0)).containsExactly(0.1f, 0.2f, 0.3f);
        assertThat(vectors.get(1)).containsExactly(0.4f, 0.5f, 0.6f);
    }

    @Test
    void 응답_차원이_설정과_다르면_즉시_예외() throws IOException {
        // 모델을 바꿨는데(예: 3차원) 설정·테이블은 1024 인 상황
        String url = fakeServer(200, """
                {"data":[{"index":0,"embedding":[0.1,0.2,0.3]}]}""");

        assertThatThrownBy(() -> client(url, 1024).embed(List.of("환불")))
                .isInstanceOf(EmbeddingDimensionMismatchException.class)
                .hasMessageContaining("1024").hasMessageContaining("응답=3");
    }

    @Test
    void 모델_이름_틀림_404는_서버_오류() throws IOException {
        String url = fakeServer(404, """
                {"error":{"message":"model \\"bge-xx\\" not found"}}""");

        assertThatThrownBy(() -> client(url, 3).embed(List.of("환불")))
                .isInstanceOf(EmbeddingServerException.class)
                .hasMessageContaining("not found");
    }

    @Test
    void 서버가_꺼져_있으면_EmbeddingUnavailable() throws IOException {
        int closedPort;
        try (ServerSocket s = new ServerSocket(0)) {
            closedPort = s.getLocalPort();       // 잡았다가 바로 닫음 → 아무도 안 듣는 포트
        }
        assertThatThrownBy(() -> client("http://127.0.0.1:" + closedPort + "/v1", 3).embed(List.of("환불")))
                .isInstanceOf(EmbeddingUnavailableException.class)
                .hasMessageContaining("연결 실패");
    }
}
