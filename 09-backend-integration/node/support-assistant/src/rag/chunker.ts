/**
 * 문서 → 조각(청크) 나누기 (step06). 04-rag/chunker.py 를 **글자까지 같은 결과**로 옮긴 순수 함수.
 * (Spring 판 Chunker 와 같은 역할. DB·HTTP 를 모른다 → 테스트가 쉽다)
 *
 * 전략 (Markdown 매뉴얼 기준):
 *   1. `## ` 섹션 단위로 먼저 자른다 → 의미 단위가 유지된다. `# ` 문서 제목 줄은 버린다
 *   2. 섹션이 maxChars 보다 길면 줄 단위로 다시 묶고, 앞 조각의 끝 overlap 글자를 다음 조각 앞에 붙인다
 *   3. 조각마다 `[문서제목 > 섹션제목]` 머리말 → 조각만 떼어 봐도 무슨 문서의 어느 부분인지 안다
 *
 * 글자 수 주의: Python len() 은 코드 포인트, JS length 는 UTF-16 단위. 한글(BMP)은 둘 다 1 이라 샘플에서는 같다.
 * 이모지(서로게이트 쌍)가 들어가면 길이와 overlap 자르는 위치가 달라질 수 있다.
 */

export const ACCESS_ROLES = ['agent', 'admin'] as const; // 상담원 공개 / 내부 전용
export type AccessRole = (typeof ACCESS_ROLES)[number];

export interface SourceDocument {
  title: string;
  accessRole: string;
  sourceUri: string;
  body: string;
}

export interface Chunk {
  /** 문서 안에서 0 부터 */
  index: number;
  section: string;
  /** 머리말 포함 (임베딩·LLM 에 넣는 텍스트) */
  content: string;
}

export const DEFAULT_MAX_CHARS = 300;
export const DEFAULT_OVERLAP = 50;

/**
 * Python str.splitlines() 흉내: \n, \r\n, \r 로 자르고 **끝의 빈 줄 하나는 만들지 않는다**.
 * (JS 'a\n'.split('\n') 은 ['a', ''] 로 빈 문자열이 하나 더 생긴다)
 */
export function splitLines(text: string): string[] {
  if (text === '') return [];
  const lines = text.split(/\r\n|\r|\n/);
  if (lines[lines.length - 1] === '') lines.pop();
  return lines;
}

/**
 * `---` 로 감싼 머리말(front matter)에서 title, access_role 을 읽는다.
 * title 이 없으면 파일 이름(확장자 뺀 것), access_role 이 없으면 agent.
 */
export function parseMarkdown(fileName: string, text: string, sourceUri = fileName): SourceDocument {
  const meta: Record<string, string> = {};
  let body = text;
  const m = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(text);
  if (m) {
    for (const line of splitLines(m[1]!)) {
      const colon = line.indexOf(':'); // Python str.partition(':') — 첫 콜론 기준
      const key = colon < 0 ? line : line.slice(0, colon);
      const value = colon < 0 ? '' : line.slice(colon + 1);
      meta[key.trim()] = value.trim();
    }
    body = m[2]!;
  }
  return {
    title: meta.title ?? fileName.replace(/\.[^.]*$/, ''),
    accessRole: meta.access_role ?? 'agent',
    sourceUri,
    body,
  };
}

/** `## 제목` 기준으로 [섹션 제목, 본문] 목록. `# 문서 제목` 줄은 버리고, 빈 섹션도 버린다. */
export function splitSections(body: string): [string, string][] {
  const sections: [string, string][] = [];
  let title = '';
  let lines: string[] = [];
  for (const line of splitLines(body)) {
    if (line.startsWith('## ')) {
      if (lines.length > 0 && lines.join('').trim()) sections.push([title, lines.join('\n').trim()]);
      title = line.slice(3).trim();
      lines = [];
    } else if (line.startsWith('# ')) {
      continue;
    } else {
      lines.push(line);
    }
  }
  if (lines.join('').trim()) sections.push([title, lines.join('\n').trim()]);
  return sections;
}

/** 긴 본문을 줄 단위로 maxChars 이하로 묶고, 다음 조각 앞에 이전 조각의 끝 overlap 글자를 붙인다. */
export function splitLong(text: string, maxChars: number, overlap: number): string[] {
  if (text.length <= maxChars) return [text];
  const pieces: string[] = [];
  let current = '';
  for (const line of splitLines(text)) {
    if (current && current.length + line.length + 1 > maxChars) {
      pieces.push(current.trim());
      current = overlap ? current.slice(-overlap) : ''; // = Python current[-overlap:]
    }
    current += `${line}\n`;
  }
  if (current.trim()) pieces.push(current.trim());
  return pieces;
}

export function chunkDocument(doc: Pick<SourceDocument, 'title' | 'body'>, maxChars = DEFAULT_MAX_CHARS, overlap = DEFAULT_OVERLAP): Chunk[] {
  const chunks: Chunk[] = [];
  for (const [section, text] of splitSections(doc.body)) {
    for (const piece of splitLong(text, maxChars, overlap)) {
      chunks.push({ index: chunks.length, section, content: `[${doc.title} > ${section}]\n${piece}` });
    }
  }
  return chunks;
}
