package com.example.assistant.ops.health;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.LongSupplier;

/**
 * readiness 검사 (step09) — 의존성을 <b>실제로</b> 찔러 본다. 08 main.py 의 /health 를 옮기면서 두 가지를 고쳤다:
 *   1) 08 은 Ollama /api/version 만 봤다 → 서버는 살아 있는데 <b>모델이 안 받아져 있으면</b> UP 이었다.
 *      여기서는 OpenAI 호환 GET {base-url}/models 목록에 설정한 모델이 있는지 본다 (vLLM 도 같은 API).
 *   2) 임베딩 서버도 따로 본다 (운영에서는 LLM 과 다른 서버일 수 있다 — vLLM + TEI).
 *
 *   db        : SELECT count(*) FROM support.document_chunk. 0 이어도 <b>UP</b> (+ 경고 문구) — 문서 미등록은 "기능 저하"(no_doc 응답)지
 *               장애가 아니다. DOWN 으로 하면 로드밸런서가 트래픽을 끊어 문의 목록 같은 기존 기능까지 멈춘다.
 *   llm       : GET {ai.local.base-url}/models → ai.local.model 이 있나
 *   embedding : GET {rag.embedding.base-url}/models → rag.embedding.model 이 있나
 *
 * <b>step10 에서 바꾼 판단</b>: HTTP 상태(UP/DOWN)는 <b>db 만</b> 정한다. llm·embedding 이 down 이면 UP 그대로 + {@code degraded} 목록.
 *   이유 1) 부하 때 Ollama 목록 조회가 3초를 넘어 ready 503 이 났는데, 앱은 그동안 초안을 정상으로 만들었다 (step10 실측).
 *   이유 2) LLM 은 모든 인스턴스가 같이 쓰는 외부 의존성이다. LLM 이 죽으면 <b>모든</b> 인스턴스가 not ready →
 *          로드밸런서가 전부 빼서 AI 와 상관없는 문의 목록·답변 등록까지 멈춘다 (chunks=0 을 UP 으로 둔 것과 같은 이유).
 *          초안 요청은 어차피 503 + stage 로 개별 실패하고, LLM 장애 알림은 지표(llm_error)와 이 degraded 로 본다.
 *   db 는 남긴다: 이 앱의 모든 API(기존 문의 포함)가 DB 없이는 못 돈다 → 트래픽을 빼는 게 맞다.
 *
 * 세 검사는 <b>병렬</b>, 각각 짧은 타임아웃 (기본 3초). 직렬로 하면 셋이 다 느릴 때 9초 → 오케스트레이터의 probe 타임아웃을 넘는다.
 * Spring 의존 없는 클래스 (HealthConfig 가 Bean 으로 만든다) — 테스트에서 가짜 서버·가짜 DB 로 바로 만든다.
 */
public class DependencyHealth {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    /** 검사 하나의 대상 (base-url 이 null 이면 검사하지 않음 — 예: ai.provider=anthropic) */
    public record ModelEndpoint(String baseUrl, String apiKey, String model) {
    }

    /** 이 검사가 down 이면 not ready (트래픽을 뺀다). 나머지(llm, embedding)는 degraded 로만 알린다 — step10 */
    public static final List<String> REQUIRED = List.of("db");

    /**
     * @param checks   이름 → "ok (...)" 또는 "down: ..."
     * @param degraded down 이지만 트래픽은 계속 받는 의존성 (llm, embedding). 비어 있으면 모두 정상
     */
    public record Report(boolean up, Map<String, String> checks, List<String> degraded) {
        public String status() {
            return up ? "UP" : "DOWN";
        }

        /** checks 만으로 판정: REQUIRED 가 모두 ok 면 up, 그 밖의 down 은 degraded */
        public static Report of(Map<String, String> checks) {
            boolean up = REQUIRED.stream().allMatch(k -> checks.getOrDefault(k, "down").startsWith("ok"));
            List<String> degraded = checks.entrySet().stream()
                    .filter(e -> !REQUIRED.contains(e.getKey()) && !e.getValue().startsWith("ok"))
                    .map(Map.Entry::getKey)
                    .toList();
            return new Report(up, checks, degraded);
        }
    }

    private final ModelEndpoint llm;
    private final ModelEndpoint embedding;
    private final LongSupplier chunkCount;   // DB 검사 (JdbcTemplate 쿼리). 테스트에서 가짜로
    private final Duration timeout;
    private final HttpClient http;
    private final ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

    public DependencyHealth(ModelEndpoint llm, ModelEndpoint embedding, LongSupplier chunkCount, Duration timeout) {
        this.llm = llm;
        this.embedding = embedding;
        this.chunkCount = chunkCount;
        this.timeout = timeout;
        this.http = HttpClient.newBuilder().connectTimeout(timeout).build();
    }

    public Report check() {
        Map<String, CompletableFuture<String>> futures = new LinkedHashMap<>();
        futures.put("db", CompletableFuture.supplyAsync(this::checkDb, executor));
        futures.put("llm", CompletableFuture.supplyAsync(() -> checkModel(llm), executor));
        futures.put("embedding", CompletableFuture.supplyAsync(() -> checkModel(embedding), executor));

        Map<String, String> checks = new LinkedHashMap<>();
        long deadline = System.nanoTime() + timeout.plusMillis(500).toNanos();   // 전체 상한 (DB 커넥션 대기처럼 안에서 못 끊는 것 대비)
        futures.forEach((name, f) -> checks.put(name, await(f, deadline)));
        return Report.of(checks);
    }

    private static String await(CompletableFuture<String> f, long deadlineNanos) {
        try {
            return f.get(Math.max(0, deadlineNanos - System.nanoTime()), TimeUnit.NANOSECONDS);
        } catch (TimeoutException e) {
            f.cancel(true);
            return "down: timeout";
        } catch (ExecutionException e) {
            return down(e.getCause());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "down: interrupted";
        }
    }

    String checkDb() {
        try {
            long n = chunkCount.getAsLong();
            return n == 0 ? "ok (chunks=0, warning: no documents — drafts will be no_doc)" : "ok (chunks=" + n + ")";
        } catch (RuntimeException e) {
            return down(e);
        }
    }

    String checkModel(ModelEndpoint target) {
        if (target == null || target.baseUrl() == null || target.baseUrl().isBlank()) {
            return "ok (not checked)";
        }
        try {
            HttpRequest.Builder req = HttpRequest.newBuilder(URI.create(stripSlash(target.baseUrl()) + "/models"))
                    .timeout(timeout).GET();
            if (target.apiKey() != null && !target.apiKey().isBlank()) {
                req.header("Authorization", "Bearer " + target.apiKey());
            }
            HttpResponse<String> res = http.send(req.build(), HttpResponse.BodyHandlers.ofString());
            if (res.statusCode() != 200) return "down: HTTP " + res.statusCode();
            List<String> ids = modelIds(res.body());
            return hasModel(ids, target.model())
                    ? "ok (" + target.model() + ")"
                    : "down: model not loaded (" + target.model() + ")";
        } catch (HttpTimeoutException e) {
            return "down: timeout";
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "down: interrupted";
        } catch (Exception e) {
            return down(e);
        }
    }

    /** OpenAI 호환 {"data":[{"id":"qwen2.5:7b"}, ...]} 에서 id 목록 */
    static List<String> modelIds(String body) {
        List<String> ids = new ArrayList<>();
        JsonNode data = JSON.readTree(body).path("data");
        for (JsonNode m : data) ids.add(m.path("id").asString());
        return ids;
    }

    /** Ollama 는 태그 없이 받은 모델을 "bge-m3:latest" 로 보여 준다 → 설정 "bge-m3" 와 같은 것으로 본다 */
    static boolean hasModel(List<String> ids, String model) {
        if (model == null) return false;
        String base = model.endsWith(":latest") ? model.substring(0, model.length() - ":latest".length()) : model;
        return ids.contains(model) || ids.contains(base) || ids.contains(base + ":latest");
    }

    /**
     * 예외 클래스 이름만 ("down: ConnectException"). 메시지에는 접속 문자열·비밀번호가 섞일 수 있어 응답에 안 넣는다.
     * 맨 안쪽 원인까지 파고들지 않는다: JDK HttpClient 의 연결 거부는 ConnectException ← ClosedChannelException 이라
     * 맨 안쪽은 오히려 알아보기 어렵다 (테스트로 확인). 비동기 포장(CompletionException)만 벗긴다.
     */
    private static String down(Throwable e) {
        Throwable t = e;
        while (t instanceof java.util.concurrent.CompletionException && t.getCause() != null) t = t.getCause();
        return "down: " + t.getClass().getSimpleName();
    }

    private static String stripSlash(String url) {
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }
}
