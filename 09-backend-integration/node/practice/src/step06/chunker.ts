/**
 * Step06 실습: 문서 → 조각(청크) 나누기 — 04-rag/chunker.py 와 **글자까지 같은 결과**
 *
 * 왜: 임베딩 모델은 짧은 글일수록 뜻을 잘 담는다. 문서 통째로는 "환불 기간" 질문과 거리가 멀어진다.
 *     그래서 `## 섹션` 단위로 자르고, 조각마다 `[문서제목 > 섹션제목]` 머리말을 붙인다
 *     ("3~5일 안에 돌려드립니다" 만 떼어 보면 환불인지 배송인지 모르니까).
 *
 * 할 일: TODO 1~4 를 채워서 test/step06/chunker.test.ts 를 전부 초록으로.
 *   npx vitest run test/step06
 * 막히면: solutions/step06/chunker.ts,
 *        완성본: node/support-assistant/src/rag/chunker.ts, 원본: 04-rag/chunker.py
 *
 * 글자 수: Python len() 은 코드 포인트, JS length 는 UTF-16 단위. 한글은 둘 다 1 이라 같다.
 */

export interface SourceDocument {
  title: string;
  accessRole: string;
  sourceUri: string;
  body: string;
}

export interface Chunk {
  index: number;
  section: string;
  content: string;
}

/**
 * Python str.splitlines() 흉내 (주어진 도구 — 고칠 필요 없다).
 * JS 'a\n'.split('\n') 은 ['a', ''] 로 끝에 빈 문자열이 하나 더 생긴다 → 그걸 뺀다.
 */
export function splitLines(text: string): string[] {
  if (text === '') return [];
  const lines = text.split(/\r\n|\r|\n/);
  if (lines[lines.length - 1] === '') lines.pop();
  return lines;
}

/**
 * TODO 1: front matter 읽기
 *   text 가 "---\n(머리말)\n---\n(본문)" 모양이면 머리말 줄마다 "키: 값" (첫 콜론 기준, 양쪽 공백 제거)
 *   title 이 없으면 파일 이름에서 확장자 뺀 것, access_role 이 없으면 'agent'. body = 머리말 뒤 전부
 *   힌트: /^---\n([\s\S]*?)\n---\n([\s\S]*)$/   (JS 의 . 은 줄바꿈을 못 넘는다 → [\s\S])
 */
export function parseMarkdown(fileName: string, text: string, sourceUri = fileName): SourceDocument {
  void fileName;
  void text;
  void sourceUri;
  throw new Error('TODO');
}

/**
 * TODO 2: `## 제목` 기준으로 [섹션 제목, 본문] 목록
 *   - `## ` 로 시작하는 줄 = 새 섹션 (제목은 3글자 뒤부터, trim)
 *   - `# ` 로 시작하는 줄 (문서 제목) 은 버린다
 *   - 본문 = 줄들을 '\n' 으로 이어 trim. 내용이 공백뿐인 섹션은 버린다
 *   - 첫 `## ` 앞에 글이 있으면 섹션 제목 '' 로
 */
export function splitSections(body: string): [string, string][] {
  void body;
  throw new Error('TODO');
}

/**
 * TODO 3: 긴 본문 나누기
 *   - text 가 maxChars 이하면 [text]
 *   - 아니면 줄 단위로 current 에 `줄 + '\n'` 을 쌓다가, (current 가 비어 있지 않고) current.length + line.length + 1 > maxChars 이면
 *     current.trim() 을 조각으로 내보내고, current = current 의 끝 overlap 글자 (overlap 이 0 이면 '')
 *   - 끝나고 current 가 공백이 아니면 마지막 조각
 *   힌트: Python current[-overlap:] = JS current.slice(-overlap)
 */
export function splitLong(text: string, maxChars: number, overlap: number): string[] {
  void text;
  void maxChars;
  void overlap;
  throw new Error('TODO');
}

/**
 * TODO 4: 섹션마다 splitLong → 조각마다 content = `[문서제목 > 섹션제목]\n` + 조각, index 는 문서 안에서 0 부터
 */
export function chunkDocument(doc: Pick<SourceDocument, 'title' | 'body'>, maxChars = 300, overlap = 50): Chunk[] {
  void doc;
  void maxChars;
  void overlap;
  throw new Error('TODO');
}
