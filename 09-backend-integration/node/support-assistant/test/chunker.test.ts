import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { chunkDocument, parseMarkdown, splitLong } from '../src/rag/chunker';
import { loadSampleDocs } from '../src/rag/sampleDocs';

/**
 * step06 청커: 04-rag/chunker.py 와 **글자까지 같은 결과**인가.
 * fixtures/python-chunks.json = chunker.py 로 샘플 4개를 실제로 자른 결과 (2026-12-03 생성).
 */
const python = JSON.parse(readFileSync(new URL('./fixtures/python-chunks.json', import.meta.url), 'utf8')) as {
  title: string;
  chunks: { index: number; section: string; content: string }[];
}[];

describe('chunker (step06)', () => {
  it('샘플 4개 → 4·3·5·5 = 17조각, front matter 의 title·access_role', async () => {
    const docs = await loadSampleDocs();
    expect(docs.map((d) => [d.title, d.accessRole, d.sourceUri])).toEqual([
      ['계정 및 보안 안내', 'agent', 'docs/account_security.md'],
      ['보상 및 예외 처리 기준 (내부)', 'admin', 'docs/internal_compensation.md'],
      ['환불 및 반품 규정', 'agent', 'docs/refund_policy.md'],
      ['배송 안내', 'agent', 'docs/shipping_policy.md'],
    ]);
    const counts = docs.map((d) => chunkDocument(d).length);
    expect(counts).toEqual([4, 3, 5, 5]);
    expect(counts.reduce((a, b) => a + b)).toBe(17);
  });

  it('첫 조각은 머리말 + 본문, 글자 그대로', async () => {
    const [first] = await loadSampleDocs();
    expect(chunkDocument(first!)[0]).toEqual({
      index: 0,
      section: '1. 비밀번호 재설정',
      content:
        '[계정 및 보안 안내 > 1. 비밀번호 재설정]\n' +
        '로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.\n' +
        '상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.\n' +
        '고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다.',
    });
  });

  it('17조각 전부 Python chunker.py 결과와 같다', async () => {
    const docs = await loadSampleDocs();
    expect(docs.map((d) => ({ title: d.title, chunks: chunkDocument(d) }))).toEqual(python);
  });

  it('긴 섹션: 줄 단위로 묶고 앞 조각 끝 overlap 글자를 다음 조각 앞에 (Python 실측값과 같음)', () => {
    const text = '첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다\n셋째 줄 계정 규정입니다';
    // Python: split_long(t, 30, 5)
    expect(splitLong(text, 30, 5)).toEqual(['첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다', '정입니다\n셋째 줄 계정 규정입니다']);
    expect(splitLong(text, 30, 0)).toEqual(['첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다', '셋째 줄 계정 규정입니다']);
    expect(splitLong('짧은 글', 30, 5)).toEqual(['짧은 글']);
  });

  it('# 줄과 빈 섹션은 버리고, index 는 문서 안에서 0 부터 이어진다', () => {
    const body = '# 메모\n\n## 가\n첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다\n셋째 줄 계정 규정입니다\n\n## 빈 섹션\n\n## 나\n짧은 본문\n';
    expect(chunkDocument({ title: '메모', body }, 30, 5)).toEqual([
      { index: 0, section: '가', content: '[메모 > 가]\n첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다' },
      { index: 1, section: '가', content: '[메모 > 가]\n정입니다\n셋째 줄 계정 규정입니다' },
      { index: 2, section: '나', content: '[메모 > 나]\n짧은 본문' },
    ]);
  });

  it('front matter 가 없으면 title = 파일 이름, access_role = agent, ## 앞 글은 섹션 이름 없이', () => {
    const doc = parseMarkdown('faq_notes.md', '머리말 없는 글\n## A\nx\n');
    expect(doc).toMatchObject({ title: 'faq_notes', accessRole: 'agent', body: '머리말 없는 글\n## A\nx\n' });
    expect(chunkDocument(doc).map((c) => c.content)).toEqual(['[faq_notes > ]\n머리말 없는 글', '[faq_notes > A]\nx']);
  });
});
