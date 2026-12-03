/**
 * Step06 정답 (src/step06/chunker.ts 에 통째로 복사해도 테스트가 통과한다).
 * 완성본과 같은 코드 → support-assistant/src/rag/chunker.ts (원본 알고리즘: 04-rag/chunker.py)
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
