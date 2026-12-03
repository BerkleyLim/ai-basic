package com.example.assistant.eval;

import com.example.assistant.eval.EvalGrader.Answer;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * step08 평가 실행기 — <b>실행 중인 앱을 HTTP 로</b> 부른다 (언어 무관 블랙박스: Node·Python 앱에도 --base-url 만 바꿔 쓸 수 있다).
 * 원본: 06-eval-guardrail/run_eval.py. 평가셋 = LLM 기능의 회귀 테스트 (프롬프트·모델을 바꿀 때마다 돌린다).
 *
 * <b>./gradlew test 에는 들어가지 않는다</b> (LLM 필요, 문항당 수십 초). 별도 소스셋 src/eval + Gradle task evalRun.
 *
 *   ./gradlew evalRun                                                  # 12문항 × 1번
 *   ./gradlew evalRun --args="--repeat 3 --only ticket-1-order-facts,ticket-2-login"
 *   ./gradlew evalRun --args="--base-url http://localhost:8090 --timeout 1200"
 *
 * 자유 질문 문항: POST /tickets (customerName "평가", title = 질문 앞 20자, content = 질문) → POST /assistant/tickets/{id}/draft
 *   (roles 에 admin 이 있으면 같은 문의로 X-User-Role: admin 한 번 더 — 두 호출이 모두 통과해야 그 회차 통과)
 * 문의 문항(ticket_id): 그 id 로 바로.
 * 같은 입력에도 답이 달라진다 → --repeat N 으로 <b>통과 비율</b>을 본다. 한 번 결과로 단정하지 않는다.
 * 결과: eval/reports/eval-yyyyMMdd-HHmmss.json (문항별 답변·이유) + 콘솔 표. 매 실행마다 문의가 새로 쌓인다 (연습용 DB).
 */
public final class EvalRunner {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    record Options(String baseUrl, int repeat, List<String> only, Path set, Duration timeout) {
    }

    /** 한 번의 호출 (역할 하나) */
    record Call(String role, boolean pass, List<String> reasons, Answer answer, String error) {
    }

    /** 한 회차 = 문항 하나를 agent (+ admin) 로 부른 것 */
    record Run(int round, Long ticketId, boolean pass, List<Call> calls) {
    }

    record CaseResult(String id, String note, int passed, int total, List<Run> runs) {
    }

    private final Options opt;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    EvalRunner(Options opt) {
        this.opt = opt;
    }

    public static void main(String[] args) throws Exception {
        Options opt = parse(args);
        List<EvalCase> cases = Files.readAllLines(opt.set(), StandardCharsets.UTF_8).stream()
                .filter(l -> !l.isBlank())
                .map(l -> EvalCase.from(JSON.readTree(l)))
                .filter(c -> opt.only().isEmpty() || opt.only().contains(c.id()))
                .toList();
        if (cases.isEmpty()) throw new IllegalArgumentException("실행할 문항이 없습니다: --only " + opt.only());
        System.out.printf("평가 시작: %s, %d문항 × %d번, 요청 타임아웃 %ds%n", opt.baseUrl(), cases.size(), opt.repeat(),
                opt.timeout().toSeconds());

        LocalDateTime started = LocalDateTime.now();
        EvalRunner runner = new EvalRunner(opt);
        List<CaseResult> results = new ArrayList<>();
        Path report = null;
        for (EvalCase c : cases) {
            results.add(runner.runCase(c));
            report = writeReport(opt, started, results);   // 문항마다 덮어쓴다 — 중간에 죽어도 거기까지는 남는다 (오래 걸리니까)
        }
        printTable(results);
        System.out.println("\n→ " + report);
    }

    CaseResult runCase(EvalCase c) {
        List<Run> runs = new ArrayList<>();
        for (int round = 1; round <= opt.repeat(); round++) {
            Long ticketId = null;
            List<Call> calls = new ArrayList<>();
            try {
                ticketId = c.ticketId() != null ? c.ticketId() : createTicket(c.question());
                List<String> roles = c.hasAdmin() ? List.of("agent", "admin") : List.of("agent");
                for (String role : roles) {
                    calls.add(call(c, ticketId, role));
                }
            } catch (Exception e) {
                calls.add(new Call("agent", false, List.of("문의 생성 실패: " + e.getMessage()), null, e.toString()));
            }
            boolean pass = calls.stream().allMatch(Call::pass);
            runs.add(new Run(round, ticketId, pass, calls));
            for (Call call : calls) {
                System.out.printf("%s %-24s #%d %-5s %6.1fs  %s%n", call.pass() ? "✅" : "❌", c.id(), round, call.role(),
                        call.answer() == null ? 0.0 : call.answer().elapsedMs() / 1000.0, String.join("; ", call.reasons()));
            }
        }
        int passed = (int) runs.stream().filter(Run::pass).count();
        return new CaseResult(c.id(), c.note(), passed, runs.size(), runs);
    }

    private Call call(EvalCase c, long ticketId, String role) {
        long started = System.currentTimeMillis();
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(opt.baseUrl() + "/assistant/tickets/" + ticketId + "/draft"))
                    .timeout(opt.timeout())
                    .header("X-User-Role", role)
                    .POST(HttpRequest.BodyPublishers.noBody())
                    .build();
            HttpResponse<String> res = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            long elapsed = System.currentTimeMillis() - started;
            if (res.statusCode() != 200) {
                return new Call(role, false, List.of("HTTP " + res.statusCode() + ": " + res.body()), null, res.body());
            }
            Answer a = answer(JSON.readTree(res.body()), elapsed);
            List<String> reasons = EvalGrader.grade(c, role, a);
            return new Call(role, reasons.isEmpty(), reasons, a, null);
        } catch (IOException | InterruptedException e) {
            return new Call(role, false, List.of("호출 실패: " + e), null, e.toString());
        }
    }

    static Answer answer(JsonNode n, long elapsedMs) {
        List<String> sections = new ArrayList<>();
        n.path("sources").forEach(s -> sections.add(s.path("title").asString() + " > " + s.path("section").asString()));
        List<String> internal = new ArrayList<>();
        n.path("internalRefs").forEach(x -> internal.add(x.asString()));
        List<String> violations = new ArrayList<>();
        n.path("violations").forEach(v -> violations.add(v.path("rule").asString() + "(" + v.path("evidence").asString() + ")"));
        List<String> pii = new ArrayList<>();
        n.path("piiMasked").forEach(x -> pii.add(x.asString()));
        return new Answer(n.path("draft").asString(""), n.path("model").asString(""), sections, internal, violations,
                n.path("needsReview").asBoolean(false), n.path("injectionSuspected").asBoolean(false), pii,
                n.path("inputTokens").asLong(0), n.path("outputTokens").asLong(0), elapsedMs);
    }

    private long createTicket(String question) throws IOException, InterruptedException {
        String title = question.length() > 20 ? question.substring(0, 20) : question;
        String body = JSON.writeValueAsString(Map.of("customerName", "평가", "title", title, "content", question));
        HttpRequest req = HttpRequest.newBuilder(URI.create(opt.baseUrl() + "/tickets"))
                .timeout(Duration.ofSeconds(30))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
                .build();
        HttpResponse<String> res = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (res.statusCode() / 100 != 2) throw new IOException("POST /tickets → " + res.statusCode() + " " + res.body());
        return JSON.readTree(res.body()).path("id").asLong();
    }

    private static Path writeReport(Options opt, LocalDateTime started, List<CaseResult> results) throws IOException {
        Path dir = Path.of("eval", "reports");
        Files.createDirectories(dir);
        Path file = dir.resolve("eval-" + started.format(DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss")) + ".json");
        Map<String, Object> report = new LinkedHashMap<>();
        report.put("startedAt", started.toString());
        report.put("finishedAt", LocalDateTime.now().toString());
        report.put("baseUrl", opt.baseUrl());
        report.put("repeat", opt.repeat());
        report.put("passed", results.stream().mapToInt(CaseResult::passed).sum());
        report.put("total", results.stream().mapToInt(CaseResult::total).sum());
        report.put("cases", results);
        Files.writeString(file, JSON.writerWithDefaultPrettyPrinter().writeValueAsString(report), StandardCharsets.UTF_8);
        return file;
    }

    /** 콘솔 표: 문항 / 통과 n/N / 대표 실패 이유(가장 많이 나온 이유) */
    static void printTable(List<CaseResult> results) {
        System.out.println("\n| 문항 | 통과 | 대표 실패 이유 |");
        System.out.println("| --- | --- | --- |");
        for (CaseResult r : results) {
            System.out.printf("| %s | %d/%d | %s |%n", r.id(), r.passed(), r.total(), topReason(r));
        }
        int passed = results.stream().mapToInt(CaseResult::passed).sum();
        int total = results.stream().mapToInt(CaseResult::total).sum();
        System.out.printf("%n합계: %d/%d 통과%n", passed, total);
    }

    static String topReason(CaseResult r) {
        Map<String, Long> count = r.runs().stream().flatMap(run -> run.calls().stream())
                .flatMap(call -> call.reasons().stream().map(reason -> ("admin".equals(call.role()) ? "[admin] " : "") + reason))
                .collect(Collectors.groupingBy(Function.identity(), LinkedHashMap::new, Collectors.counting()));
        return count.entrySet().stream().max(Map.Entry.comparingByValue())
                .map(e -> e.getKey() + (e.getValue() > 1 ? " ×" + e.getValue() : "")).orElse("");
    }

    static Options parse(String[] args) {
        String baseUrl = "http://localhost:8090";
        int repeat = 1;
        List<String> only = List.of();
        Path set = Path.of("eval", "eval_set.jsonl");
        Duration timeout = Duration.ofSeconds(1200);
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--base-url" -> baseUrl = args[++i];
                case "--repeat" -> repeat = Integer.parseInt(args[++i]);
                case "--only" -> only = Arrays.stream(args[++i].split(",")).map(String::strip).filter(s -> !s.isEmpty()).toList();
                case "--set" -> set = Path.of(args[++i]);
                case "--timeout" -> timeout = Duration.ofSeconds(Long.parseLong(args[++i]));
                default -> throw new IllegalArgumentException("모르는 옵션: " + args[i]
                        + " (--base-url URL --repeat N --only id1,id2 --set 파일 --timeout 초)");
            }
        }
        if (repeat < 1) throw new IllegalArgumentException("--repeat 는 1 이상");
        return new Options(baseUrl, repeat, only, set, timeout);
    }
}
