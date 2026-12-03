import { readdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { parseMarkdown, type SourceDocument } from './chunker';

/**
 * 앱 안의 샘플 문서 (support-assistant/docs/*.md, 04-rag/sample_docs 를 복사해 둔 것).
 * 앱이 저장소의 다른 폴더에 기대지 않게 복사본을 쓴다 (= Spring 의 src/main/resources/docs/).
 * 파일 이름 순서 = Python load_all() 의 sorted(glob) 와 같은 순서.
 * step09: 환경 변수 SAMPLE_DOCS_DIR 로 바꿀 수 있다 — Docker 이미지에서는 코드를 dist/server.js 한 파일로 묶어서
 * 이 파일 기준 상대 경로(../../docs/)가 달라진다 (Dockerfile 이 /app/docs 로 지정).
 */
export const SAMPLE_DOCS_DIR = process.env.SAMPLE_DOCS_DIR ?? fileURLToPath(new URL('../../docs/', import.meta.url));

export async function loadSampleDocs(dir = SAMPLE_DOCS_DIR): Promise<SourceDocument[]> {
  const names = (await readdir(dir)).filter((n) => n.endsWith('.md')).sort();
  return Promise.all(names.map(async (name) => parseMarkdown(name, await readFile(`${dir}/${name}`, 'utf8'), `docs/${name}`)));
}
