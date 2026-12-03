# AI 코딩 도구 설정 이해하기 (CLAUDE.md, AGENTS.md, settings.json, Skills, Subagents, MCP)

> Claude Code, Codex 같은 AI 코딩 도구를 쓰다 보면 `CLAUDE.md`, `AGENTS.md`, `settings.json`, `.mcp.json` 같은 파일이 나온다.
> "이게 MCP 인가? RAG 인가?" 헷갈리기 쉬운데, **각각 LLM 의 다른 개념을 설정 파일로 만든 것**이다.
> 이 저장소에서 배우는 개념(system 프롬프트, RAG, Tool/MCP, 에이전트, 가드레일)이 **실제 제품에서 어떻게 쓰이는지** 보는 가장 좋은 예시.

## 한 장 요약

| 파일 / 기능 | 한 줄 설명 | LLM 개념으로 보면 | 언제 읽히나 |
| --- | --- | --- | --- |
| `CLAUDE.md` / `AGENTS.md` | 프로젝트 지침서 | **system 프롬프트** | 세션 시작 시 **항상** |
| Skills | 특정 작업용 지침 묶음 | **RAG 와 비슷** (필요할 때만 불러오기) | 관련 작업일 때만 |
| Subagents (역할 에이전트) | 역할별로 따로 일하는 AI | **에이전트**, 역할 분리 | 호출할 때 |
| `.mcp.json` | 외부 도구 연결 | **MCP** 그 자체 | 툴이 필요할 때 |
| `settings.json` | 허용/금지 명령, 권한 | **가드레일** | 도구 실행 직전 |

```mermaid
flowchart TB
    U["나 (사용자)"] --> A["AI 코딩 도구<br/>(Claude Code / Codex)"]
    subgraph CTX["LLM 에 들어가는 것 (컨텍스트)"]
        M["CLAUDE.md / AGENTS.md<br/>= 항상 붙는 system 프롬프트"]
        S["Skills<br/>= 필요할 때만 꺼내 붙이는 지침 (RAG 처럼)"]
    end
    A --> CTX
    A -- "툴 호출" --> T["기본 툴<br/>파일 읽기/쓰기, 셸"]
    A -- "툴 호출 (MCP)" --> MCP["MCP 서버<br/>DB 조회, 사내 API, 브라우저 ..."]
    A -- "일 맡기기" --> SUB["Subagents<br/>튜터 · 리뷰어 · 운영 훈련관"]
    G["settings.json<br/>= 가드레일 (허용/금지)"] -. 검사 .-> T
    G -. 검사 .-> MCP
```

## 1. `CLAUDE.md` / `AGENTS.md` = system 프롬프트

- LLM 은 기억이 없다 (stateless, [00 개념](../00-concepts/README.md)). 매 세션 프로젝트 규칙을 다시 알려줘야 한다.
- 그걸 매번 타이핑하지 않게 **파일로 둔 것**. 세션이 시작되면 도구가 자동으로 읽어서 system 프롬프트처럼 붙인다.
- 도구별 이름만 다르다:

| 도구 | 파일 |
| --- | --- |
| Claude Code | `CLAUDE.md` |
| Codex | `AGENTS.md` |

- 이 저장소는 **공통 규칙을 `AGENTS.md` 한 곳에** 쓰고, `CLAUDE.md` 는 그걸 불러오기만 한다 → 내용이 두 군데로 갈라지지 않는다.
- 하위 폴더에도 둘 수 있다 (예: `09-backend-integration/spring/` 전용 규칙). 해당 폴더 작업 때 추가로 읽힌다.

**잘 쓰는 법**: 짧게, 명령형으로, "왜" 를 한 줄. 매번 붙는 만큼 **길수록 토큰 비용과 집중력 손해** (컨텍스트 윈도우 개념).

## 2. Skills = 필요할 때만 꺼내 쓰는 지침 (RAG 와 비슷한 발상)

- 모든 지침을 `CLAUDE.md` 에 넣으면 너무 길어진다.
- Skill 은 "**이름 + 설명**" 만 항상 보이고, **본문은 관련 작업일 때만** 불러온다.
- RAG 가 "질문과 관련된 문서 조각만 찾아서 넣는" 것과 같은 발상: **필요한 지식만 컨텍스트에 넣기.**
- 차이: RAG 는 임베딩으로 **검색**, Skill 은 LLM 이 설명을 보고 **스스로 고른다** (툴 선택과 같은 방식).

| | RAG | Skill |
| --- | --- | --- |
| 무엇을 넣나 | 문서 조각 (지식) | 작업 절차 (방법) |
| 어떻게 고르나 | 벡터 유사도 검색 | LLM 이 description 보고 판단 |
| 예 | "환불 규정 FAQ" | "step 문서 작성 절차" |

## 3. Subagents = 역할 분리 (사용자A, 사용자B ...)

- 한 AI 에게 다 시키지 않고, **역할별 지침과 권한을 가진 AI** 를 따로 둔다.
- 각자 **별도 컨텍스트**에서 일하고 결과만 돌려준다 → 메인 대화가 지저분해지지 않는다.
- 이 저장소의 역할:

| 역할 | 하는 일 | 권한 |
| --- | --- | --- |
| `tutor` (튜터) | 개념을 쉬운 말 + Java 비유로 설명, 확인 질문 | 읽기만 |
| `practice-reviewer` (리뷰어) | 내가 푼 실습 코드를 정답과 비교해 피드백 | 읽기 + 실행 |
| `ops-drill` (운영 훈련관) | 장애 시나리오 출제 → 내 대응 채점 | 읽기만 |

- **05 Agent 단계와 같은 개념**: "역할/툴/권한을 나눈 에이전트". 그 실물이 여기 있다.

## 4. MCP = 외부 도구 연결

- 이건 진짜 MCP 다 ([02 단계](../02-tool-calling-mcp/README.md)).
- `.mcp.json` (Claude Code) / `config.toml` (Codex) 에 MCP 서버를 등록하면 AI 가 그 툴을 쓸 수 있다.
- 예: 02 단계에서 만들 "문의 조회 MCP 서버" 를 등록 → Claude Code 에서 "3번 문의 요약해줘" 가 동작.
- **설정 파일은 "연결 정보" 일 뿐**, 툴 자체는 MCP 서버(우리가 만드는 프로그램)에 있다.

## 5. `settings.json` = 가드레일 (권한)

- AI 가 실행해도 되는 명령 / 안 되는 명령을 정한다.
- 예: `./gradlew compileJava` 는 묻지 않고 허용, `.env` 읽기는 금지.
  - 금지는 **진짜 비밀 파일만** 좁게: `.env`, `.env.local`, `.env.*.local`. 처음에 `.env.*` 로 넓게 막았더니 비밀값이 없는 `.env.example` 까지 막혔다 ([TIL 2026-12-01](til/2026-12-01.md)).
- **06 가드레일 단계와 같은 원칙**: "하지 마" 를 프롬프트에 쓰는 건 부탁일 뿐, **코드(설정)로 막아야 진짜 막힌다.**
  - `AGENTS.md` 의 "`.env` 를 읽지 않는다" = 부탁
  - `settings.json` 의 `.env` 읽기 deny = 강제
- 이건 우리 Spring 앱에서 "권한은 프롬프트가 아니라 검색 SQL 에서" 와 똑같은 이야기다.

## 이 저장소의 설정 파일

| 파일 | 도구 | 커밋 | 내용 |
| --- | --- | --- | --- |
| [`AGENTS.md`](../AGENTS.md) | 공통 (Codex 가 직접 읽음) | O | **공통 지침 원본** |
| [`CLAUDE.md`](../CLAUDE.md) | Claude Code | O | `@AGENTS.md` 로 불러오기 + Claude 전용 메모 |
| [`.claude/settings.json`](../.claude/settings.json) | Claude Code | O | 공용 권한 (`.env` 읽기 금지, 커밋 푸터 끄기 등) |
| `.claude/settings.local.json` | Claude Code | X | 내 PC 전용 권한 (자동 gitignore) |
| `CLAUDE.local.md` | Claude Code | X | **개인 메모** (일정, 개인 사정 등 공개하면 안 되는 지침) |
| [`.codex/config.toml`](../.codex/config.toml) | Codex | O | 승인 정책, 샌드박스, MCP 서버 (프로젝트 신뢰 시 적용) |
| [`.agents/roles/*.md`](../.agents/roles) | 공통 | O | **역할 지침 원본** (tutor, practice-reviewer, ops-drill) |
| [`.claude/agents/*.md`](../.claude/agents) | Claude Code | O | 역할 에이전트 → 원본 role 파일을 읽게 함 |
| [`.codex/agents/*.toml`](../.codex/agents) | Codex | O | 역할 에이전트 → 원본 role 파일을 읽게 함 |
| [`.agents/skills/*/SKILL.md`](../.agents/skills) | 공통 (Codex 가 직접 읽음) | O | **Skill 원본** (`new-step`, `til`) |
| `.claude/skills` | Claude Code | O | `.agents/skills` 를 가리키는 심볼릭 링크 |
| `.mcp.json` | Claude Code | O | MCP 서버 연결: [02 mcp_server](../02-tool-calling-mcp/mcp_server/README.md) (stdio) |

### 원칙: 원본은 한 곳, 도구별 파일은 "불러오기" 만

```
AGENTS.md ◀── CLAUDE.md (@AGENTS.md)
.agents/roles/tutor.md ◀── .claude/agents/tutor.md
                       ◀── .codex/agents/tutor.toml
.agents/skills/ ◀── .claude/skills (심볼릭 링크)
```

도구마다 파일 형식이 달라도 **내용은 한 군데서만 고친다** → 두 도구가 같은 규칙으로 일한다.
(Java 로 치면 인터페이스는 하나, 도구별 구현체가 그걸 위임 호출하는 구조.)

### 사용법

| 하고 싶은 것 | Claude Code | Codex |
| --- | --- | --- |
| 개념 질문 | "tutor 에이전트로 임베딩 설명해줘" | "tutor 에이전트로 ..." |
| 실습 리뷰 | "practice-reviewer 로 ex01 리뷰해줘" | 같음 |
| 장애 훈련 | "ops-drill 로 문제 하나 내줘" | 같음 |
| Spring step 추가 | `/new-step` 또는 "step02 추가하자" | "new-step 스킬로 ..." |
| 오늘 정리 | `/til` 또는 "오늘 정리해줘" | "til 스킬로 ..." |

## 실습 과제 (이 기능부터 마스터)

- [ ] `CLAUDE.md` 없이 / 있을 때 같은 요청("step02 문서 만들어줘")을 해보고 결과 차이 보기
- [ ] `AGENTS.md` 에 규칙 하나 추가 (예: "코드 블록에는 항상 실행 위치 주석") → 다음 세션에서 지켜지는지 확인
- [ ] `tutor` 에게 "임베딩이 뭐야?" 물어보기, 메인 대화에 물어본 것과 비교
- [ ] `practice-reviewer` 에게 `01-llm-api/practice/ex01_basic.py` 리뷰 맡기기
- [ ] `ops-drill` 로 장애 시나리오 1개 풀기
- [ ] `settings.json` 의 deny 를 확인: AI 에게 `.env` 를 읽어달라고 하면 막히는지
- [ ] 직접 만든 MCP 서버(`support`)를 Claude Code 에서 승인하고 `/mcp` 로 확인, "3번 문의 조회해줘" 로 호출 (설정은 이미 `.mcp.json` 에 있음)
