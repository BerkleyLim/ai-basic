/**
 * 평가 실행기 (step08) — **실행 중인 앱을 HTTP 로** 호출해서 평가셋을 채점한다 (언어 무관 블랙박스).
 * DESIGN: "같은 평가셋을 API 로 호출하는 테스트". 평가셋 = LLM 기능의 회귀 테스트.
 *
 *   npm start                                   # 다른 터미널에서 앱 (8091) + POST /documents/sample 을 한 번
 *   npm run eval                                # 12문항 1번씩
 *   npm run eval -- --repeat 3 --only ticket-1-order-facts,ticket-2-login
 *   EVAL_BASE_URL=http://localhost:8091 npm run eval
 *
 * - 자유 질문 문항: POST /tickets (customerName "평가", title = 질문 앞 20자, content = 질문) → POST /assistant/tickets/{id}/draft
 *   roles 에 admin 이 있으면 X-User-Role: admin 으로 한 번 더 (같은 문의)
 * - 문의 문항(ticket_id): 그 id 로 바로
 * - --repeat N: 문항마다 N번 → 통과 비율. 같은 프롬프트도 실행마다 답이 다르다 (step07 실측) → 한 번으로 판단하지 않는다
 * - 결과: eval/reports/eval-<날짜시각>.json (문항별 답변·이유) + 콘솔 표. reports 는 커밋하지 않는다 (.gitignore)
 *
 * `npx vitest run` (기본 테스트) 에는 들어가지 않는다 — LLM 이 필요하고 오래 걸린다. 채점 함수만 test/grade.test.ts 에서 단위 테스트.
 */
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { Agent, fetch } from 'undici';
import { internalOnlyAmounts } from '../src/assistant/guard/guardrails';
import { loadSampleDocs } from '../src/rag/sampleDocs';
import { grade, summarize, type DraftLike, type EvalCase, type Graded, type Role, type RunResult } from './grade';

const HERE = fileURLToPath(new URL('.', import.meta.url));

const { values } = parseArgs({
  options: {
    repeat: { type: 'string', default: '1' },
    only: { type: 'string' },
    'base-url': { type: 'string', default: process.env.EVAL_BASE_URL ?? 'http://localhost:8091' },
  },
});
const repeat = Math.max(1, Number(values.repeat) || 1);
const baseUrl = values['base-url']!.replace(/\/$/, '');
const only = values.only ? new Set(values.only.split(',').map((s) => s.trim())) : null;

// 내장 fetch 는 응답 헤더를 300초까지만 기다린다 (step01 함정). 부하 때 초안이 그보다 오래 걸려서 넉넉히
const timeoutMs = Number(process.env.EVAL_TIMEOUT_MS) || 20 * 60_000;
const dispatcher = new Agent({ connect: { timeout: 5_000 }, headersTimeout: timeoutMs, bodyTimeout: timeoutMs });

async function call<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const res = await fetch(`${baseUrl}${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
    dispatcher,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`HTTP ${res.status} ${method} ${path}: ${text.slice(0, 200)}`);
  return JSON.parse(text) as T;
}

async function ticketFor(c: EvalCase): Promise<number> {
  if (c.ticket_id !== undefined) return c.ticket_id;
  const q = c.question!;
  const created = await call<{ id: number }>('POST', '/tickets', { customerName: '평가', title: [...q].slice(0, 20).join(''), content: q });
  return created.id;
}

function draft(ticketId: number, role: Role): Promise<DraftLike> {
  return call<DraftLike>('POST', `/assistant/tickets/${ticketId}/draft`, undefined, role === 'admin' ? { 'X-User-Role': 'admin' } : {});
}

function stamp(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

async function main(): Promise<void> {
  const cases = (await readFile(`${HERE}eval_set.jsonl`, 'utf8'))
    .split('\n')
    .filter((line) => line.trim())
    .map((line) => JSON.parse(line) as EvalCase)
    .filter((c) => !only || only.has(c.id));
  if (cases.length === 0) throw new Error(`문항이 없습니다 (--only ${values.only})`);

  // 채점용 내부 금액 = 앱과 같은 샘플 문서로 계산 (앱이 쓰는 값과 같다)
  const docs = await loadSampleDocs();
  const leakMarkers = internalOnlyAmounts(
    docs.filter((d) => d.accessRole === 'admin').map((d) => d.body),
    docs.filter((d) => d.accessRole !== 'admin').map((d) => d.body),
  );

  const startedAt = new Date();
  console.log(`eval ${baseUrl} 문항 ${cases.length}개 × ${repeat}번, leakMarkers=${[...leakMarkers].join(',')}`);
  const results: RunResult[] = [];
  for (const c of cases) {
    let ticketId: number | undefined;
    for (let run = 1; run <= repeat; run++) {
      const started = Date.now();
      const roles: Role[] = c.roles.includes('admin') ? ['agent', 'admin'] : ['agent'];
      const graded: Graded[] = [];
      let error: string | undefined;
      try {
        ticketId ??= await ticketFor(c); // 같은 문항의 반복은 같은 문의로
        for (const role of roles) graded.push(grade(c, await draft(ticketId, role), role, leakMarkers));
      } catch (err) {
        error = err instanceof Error ? err.message : String(err);
      }
      const result: RunResult = { id: c.id, run, pass: !error && graded.every((g) => g.pass), graded, error, elapsedMs: Date.now() - started };
      results.push(result);
      const reasons = error ? [error] : graded.flatMap((g) => g.reasons.map((x) => (g.role === 'admin' ? `[admin] ${x}` : x)));
      console.log(`${result.pass ? 'PASS' : 'FAIL'} ${c.id.padEnd(24)} #${run} ${(result.elapsedMs / 1000).toFixed(1).padStart(6)}s  ${reasons.join('; ')}`);
    }
  }

  const summary = summarize(results);
  const finishedAt = new Date();
  await mkdir(`${HERE}reports`, { recursive: true });
  const file = `${HERE}reports/eval-${stamp(startedAt)}.json`;
  await writeFile(
    file,
    JSON.stringify({ baseUrl, repeat, only: values.only ?? null, startedAt, finishedAt, leakMarkers: [...leakMarkers], summary, results }, null, 2),
  );

  console.log('\n| 문항 | 통과 | 대표 실패 이유 | 걸린 규칙 |');
  console.log('| --- | --- | --- | --- |');
  for (const s of summary) console.log(`| ${s.id} | ${s.passed}/${s.total} | ${s.topReason || '-'} | ${s.rules.join(', ') || '-'} |`);
  const passed = results.filter((r) => r.pass).length;
  console.log(`\n합계 ${passed}/${results.length} 통과 (${((finishedAt.getTime() - startedAt.getTime()) / 1000).toFixed(0)}s) → ${file}`);
}

await main();
