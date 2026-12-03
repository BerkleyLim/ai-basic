# 프론트엔드에서 AI 기능 연동하기

> 목표: Spring Boot 에 붙인 AI 기능(LLM, 스트리밍, Tool Calling, RAG)을 **화면에서** 쓰게 만든다.
> 짝 문서: [기존 Java / Node.js 프로젝트에 AI 붙이기](integration-java-node.md) (백엔드 쪽)

## 제일 중요한 원칙: 프론트는 LLM 을 직접 부르지 않는다

```mermaid
flowchart LR
    B["브라우저 (React 등)"] -- "우리 API 만 호출" --> S["Spring Boot"]
    S -- "API 키 보유" --> L["LLM API"]
    S --> D[("DB / pgvector")]
    S --> M["MCP 서버 / 툴"]
    B -. "❌ 직접 호출 금지" .-> L
```

| 프론트에서 직접 부르면 | 백엔드를 거치면 |
| --- | --- |
| API 키가 브라우저에 노출 → 누구나 내 돈으로 호출 | 키는 서버 환경변수에만 |
| 권한 체크 불가 (아무 문서나 검색) | 로그인 사용자 기준으로 검색 필터 |
| 비용/사용량 제한 불가 | 사용자별 rate limit, 비용 로그 |
| 프롬프트가 노출되고 조작 가능 | 프롬프트는 서버 코드에 |

→ 프론트 입장에서 AI 기능은 **"조금 느리고, 스트리밍으로 올 수도 있는 일반 API"** 일 뿐이다.

## 기능별로 프론트가 하는 일

| 백엔드 기능 | 프론트가 할 일 | Spring step |
| --- | --- | --- |
| LLM 답변 초안 | 버튼 → 로딩 → **수정 가능한** 입력창에 초안 표시 → 상담원이 고쳐서 등록 | 01 |
| 스트리밍 | 글자가 흘러나오게 표시, **취소 버튼** | 02 |
| 구조화 출력 (자동 분류) | 카테고리/긴급도 배지, 필터 | 03 |
| Tool Calling | "주문 조회 중..." 같은 진행 상태 표시 | 04 |
| MCP | 없음 (아래 참고) | 05 |
| RAG | 초안 아래 **참고 문서 목록** (백엔드가 준 출처) + 링크 | 07 |
| 평가 | 👍/👎, 상담원이 수정한 최종본 → 평가 데이터 | 08 |

### MCP 는 프론트와 무슨 관계?

브라우저는 MCP 클라이언트가 아니다. MCP 를 쓰는 쪽은 **AI 클라이언트**(Claude Code, Claude Desktop)나 **백엔드의 에이전트**다.

```
상담원 화면 → Spring API → (백엔드 에이전트가 MCP/툴 사용) → 결과
Claude Code ──────────────→ 우리 MCP 서버 (step05) → 문의 조회
```

프론트는 여전히 Spring API 만 호출한다. 화면에서 달라지는 건 "툴 실행 중" 진행 표시 정도다.

## 화면 흐름 (상담원 화면)

```mermaid
sequenceDiagram
    actor A as 상담원
    participant F as 프론트
    participant S as Spring Boot
    A->>F: 문의 상세에서 "답변 초안 만들기"
    F->>S: POST /assistant/tickets/1/draft (스트리밍)
    S-->>F: 초안 글자 조각...
    S-->>F: 마지막: 참고 문서 목록 (step07)
    F-->>A: 편집 가능한 초안 + 출처
    A->>F: 수정 후 "답변 등록"
    F->>S: POST /tickets/1/answer
```

**초안 ≠ 최종 답변.** 초안은 화면 상태로만 두고, 상담원이 등록 버튼을 눌렀을 때만 저장한다 ([노트: 왜 초안인가](notes/rag-support-assistant.md#왜-자동-발송이-아니라-초안인가)).

## 코드 예시 (React + TypeScript)

> 아래 코드는 step02 에서 실제 화면을 만들며 검증한다.

### 1. 일반 호출 (step01)

```ts
type DraftResponse = { ticketId: number; draft: string; inputTokens: number; outputTokens: number };

async function createDraft(ticketId: number): Promise<DraftResponse> {
  const res = await fetch(`/api/assistant/tickets/${ticketId}/draft`, { method: "POST" });
  if (!res.ok) {
    const problem = await res.json();          // Spring ProblemDetail
    throw new Error(problem.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}
```

### 2. 스트리밍 (step02)

`EventSource` 는 **GET 만** 된다. 초안 요청은 POST 라서 `fetch` 로 SSE 를 직접 읽는다.

```ts
async function streamDraft(ticketId: number, onText: (chunk: string) => void, signal: AbortSignal) {
  const res = await fetch(`/api/assistant/tickets/${ticketId}/draft/stream`, { method: "POST", signal });
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const events = buffer.split("\n\n");       // SSE 이벤트 구분자
    buffer = events.pop() ?? "";               // 덜 온 이벤트는 다음으로
    for (const ev of events) {
      const data = ev.split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).replace(/^ /, ""))
        .join("\n");
      if (data) onText(data);
    }
  }
}

// 사용: 취소 버튼 → controller.abort() → 서버 연결도 끊겨서 토큰 낭비가 멈춤
const controller = new AbortController();
streamDraft(1, (t) => setDraft((prev) => prev + t), controller.signal);
```

### 3. 에러를 화면에 어떻게 보여줄까

| 응답 | 의미 | 화면 |
| --- | --- | --- |
| 422 | AI 가 거절 / 답이 잘림 | "초안을 만들 수 없습니다. 직접 작성해주세요." |
| 429 | 호출량 초과 | "잠시 후 다시 시도해주세요." + 버튼 잠깐 비활성화 |
| 502 | LLM 서비스 장애 | "AI 서비스 일시 장애" (기존 기능은 계속 사용 가능) |
| 500 | 설정 오류 | 일반 오류 메시지 (상세는 서버 로그) |

**AI 기능이 실패해도 기존 화면(문의 조회, 답변 등록)은 그대로 동작해야 한다.**

## 프론트 개발자가 챙길 것

- **로딩 UX**: LLM 은 수 초~수십 초. 스피너보다 스트리밍이 체감이 훨씬 좋다.
- **연타 방지**: 요청 중에는 버튼 비활성화 (한 번 누를 때마다 돈이 나간다).
- **취소**: `AbortController` 로 요청 취소. 화면을 벗어나면 자동 취소.
- **Markdown 렌더링**: LLM 출력은 Markdown 이 섞여 온다. 렌더링한다면 **HTML sanitize 필수** (XSS).
- **출처는 백엔드 값만 표시**: 초안 본문 안의 "[문서 12]" 같은 텍스트를 링크로 믿지 말고, 응답의 `sources` 필드로 표시.
- **개발 환경**: Vite proxy 로 `/api` → `localhost:8090` (CORS 설정 없이 개발).

## 이 저장소에서의 진행

Spring 프로젝트에 `support-frontend/` (React + Vite + TypeScript) 상담원 화면을 만들어 step 마다 같이 확장한다.
→ [09 Spring 완성본 README 의 프론트 트랙](../09-backend-integration/spring/support-assistant/README.md#프론트-트랙-상담원-화면)
