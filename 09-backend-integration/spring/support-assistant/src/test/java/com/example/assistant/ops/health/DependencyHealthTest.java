package com.example.assistant.ops.health;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessResourceFailureException;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** step09: readiness 검사 — 가짜 /v1/models 서버(JDK HttpServer)와 가짜 DB 로 (Ollama·DB 없이) */
class DependencyHealthTest {

    private HttpServer server;

    private static final String MODELS = """
            {"object":"list","data":[{"id":"bge-m3:latest","object":"model"},{"id":"qwen2.5:7b","object":"model"}]}""";

    private String fakeModels(int status, String body) throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/models", ex -> {
            byte[] b = body.getBytes(StandardCharsets.UTF_8);
            ex.sendResponseHeaders(status, b.length);
            ex.getResponseBody().write(b);
            ex.close();
        });
        server.start();
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1";
    }

    /** 닫힌 포트 (서버 다운 흉내). 포트 1 같은 특수 포트는 쓰지 않는다 */
    private static String closedPort() throws IOException {
        try (ServerSocket s = new ServerSocket(0)) {
            return "http://127.0.0.1:" + s.getLocalPort() + "/v1";
        }
    }

    @AfterEach
    void stop() {
        if (server != null) server.stop(0);
    }

    private static DependencyHealth health(String llmUrl, String llmModel, String embUrl, long chunks) {
        return new DependencyHealth(new DependencyHealth.ModelEndpoint(llmUrl, "", llmModel),
                new DependencyHealth.ModelEndpoint(embUrl, "", "bge-m3"), () -> chunks, Duration.ofSeconds(2));
    }

    @Test
    void 모델이_다_있으면_UP() throws IOException {
        String url = fakeModels(200, MODELS);

        DependencyHealth.Report r = health(url, "qwen2.5:7b", url, 17).check();

        assertThat(r.up()).isTrue();
        assertThat(r.status()).isEqualTo("UP");
        assertThat(r.degraded()).isEmpty();
        assertThat(r.checks()).containsExactly(
                java.util.Map.entry("db", "ok (chunks=17)"),
                java.util.Map.entry("llm", "ok (qwen2.5:7b)"),
                java.util.Map.entry("embedding", "ok (bge-m3)"));   // Ollama 의 "bge-m3:latest" 를 "bge-m3" 로 인정
    }

    @Test
    void 서버는_살아_있는데_모델이_없으면_llm_down_이지만_UP_degraded() throws IOException {
        String url = fakeModels(200, MODELS);

        DependencyHealth.Report r = health(url, "llama3.1:8b", url, 17).check();

        // step10: llm 은 트래픽을 빼는 기준이 아니다 → UP + degraded (문의 목록 같은 기존 기능은 계속)
        assertThat(r.up()).isTrue();
        assertThat(r.degraded()).containsExactly("llm");
        assertThat(r.checks().get("llm")).isEqualTo("down: model not loaded (llama3.1:8b)");
        assertThat(r.checks().get("embedding")).startsWith("ok");
    }

    @Test
    void 임베딩_서버_연결_거부면_UP_degraded() throws IOException {
        String url = fakeModels(200, MODELS);

        DependencyHealth.Report r = health(url, "qwen2.5:7b", closedPort(), 17).check();

        assertThat(r.up()).isTrue();
        assertThat(r.degraded()).containsExactly("embedding");
        assertThat(r.checks().get("embedding")).isEqualTo("down: ConnectException");
        assertThat(r.checks().get("llm")).startsWith("ok");
    }

    @Test
    void 문서_0건은_UP_에_경고만_DB_실패는_DOWN() throws IOException {
        String url = fakeModels(200, MODELS);

        DependencyHealth.Report empty = health(url, "qwen2.5:7b", url, 0).check();
        assertThat(empty.up()).isTrue();
        assertThat(empty.checks().get("db")).startsWith("ok (chunks=0");

        DependencyHealth dbDown = new DependencyHealth(new DependencyHealth.ModelEndpoint(url, "", "qwen2.5:7b"),
                new DependencyHealth.ModelEndpoint(url, "", "bge-m3"),
                () -> { throw new DataAccessResourceFailureException("Connection refused: localhost:5433 password=ai"); },
                Duration.ofSeconds(2));
        DependencyHealth.Report r = dbDown.check();
        assertThat(r.up()).isFalse();
        assertThat(r.checks().get("db")).isEqualTo("down: DataAccessResourceFailureException").doesNotContain("password");
    }

    @Test
    void 느린_의존성은_타임아웃으로_끊는다() throws IOException {
        String url = fakeModels(200, MODELS);
        DependencyHealth slowDb = new DependencyHealth(new DependencyHealth.ModelEndpoint(url, "", "qwen2.5:7b"),
                new DependencyHealth.ModelEndpoint(url, "", "bge-m3"),
                () -> { try { Thread.sleep(10_000); } catch (InterruptedException e) { Thread.currentThread().interrupt(); } return 1L; },
                Duration.ofSeconds(1));

        long t0 = System.nanoTime();
        DependencyHealth.Report r = slowDb.check();

        assertThat(r.checks().get("db")).isEqualTo("down: timeout");
        assertThat(Duration.ofNanos(System.nanoTime() - t0)).isLessThan(Duration.ofSeconds(5));
    }

    @Test
    void 모델_이름_비교() {
        assertThat(DependencyHealth.hasModel(List.of("bge-m3:latest"), "bge-m3")).isTrue();
        assertThat(DependencyHealth.hasModel(List.of("bge-m3"), "bge-m3:latest")).isTrue();
        assertThat(DependencyHealth.hasModel(List.of("qwen2.5:7b"), "qwen2.5:14b")).isFalse();
        assertThat(DependencyHealth.modelIds(MODELS)).containsExactly("bge-m3:latest", "qwen2.5:7b");
    }
}
