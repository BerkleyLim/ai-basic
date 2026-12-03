import { readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { chunkDocument, parseMarkdown, splitLong } from '../../src/step06/chunker';

/**
 * Step06 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것.
 * 기대값은 04-rag/chunker.py 를 실제로 돌린 결과 (샘플 4개 = 4·3·5·5 = 17조각).
 * sample_docs/ = 04-rag/sample_docs 복사본 (연습장이 다른 폴더에 기대지 않게)
 */
const dir = new URL('./sample_docs/', import.meta.url);
/** 테스트 안에서 부른다 (TODO 상태에서도 파일 전체가 아니라 테스트별로 실패하게) */
const loadDocs = () =>
  readdirSync(dir)
    .filter((n) => n.endsWith('.md'))
    .sort()
    .map((name) => parseMarkdown(name, readFileSync(new URL(name, dir), 'utf8'), `docs/${name}`));

describe('step06 chunker', () => {
  it('front matter → title·access_role, 샘플 4개 = 4·3·5·5 = 17조각', () => {
    const docs = loadDocs();
    expect(docs.map((d) => [d.title, d.accessRole])).toEqual([
      ['계정 및 보안 안내', 'agent'],
      ['보상 및 예외 처리 기준 (내부)', 'admin'],
      ['환불 및 반품 규정', 'agent'],
      ['배송 안내', 'agent'],
    ]);
    const counts = docs.map((d) => chunkDocument(d).length);
    expect(counts).toEqual([4, 3, 5, 5]);
    expect(counts.reduce((a, b) => a + b)).toBe(17);
  });

  it('첫 조각: 머리말 + 본문, 글자 그대로', () => {
    expect(chunkDocument(loadDocs()[0]!)[0]).toEqual({
      index: 0,
      section: '1. 비밀번호 재설정',
      content:
        '[계정 및 보안 안내 > 1. 비밀번호 재설정]\n' +
        '로그인 화면의 비밀번호 찾기에서 휴대폰 본인 인증을 한 뒤 새 비밀번호를 설정합니다.\n' +
        '상담원은 어떤 경우에도 고객에게 비밀번호나 인증번호를 묻지 않습니다.\n' +
        '고객이 비밀번호를 알려 주려고 하면 말리고 비밀번호 찾기 절차를 안내합니다.',
    });
  });

  it('내부 문서의 마지막 조각 (index 는 문서마다 0 부터)', () => {
    const chunks = chunkDocument(loadDocs()[1]!);
    expect(chunks.map((c) => c.index)).toEqual([0, 1, 2]);
    expect(chunks[2]!.content).toBe('[보상 및 예외 처리 기준 (내부) > 3. 반복 민원 고객]\n같은 사유로 3회 이상 문의한 고객은 상위 상담 그룹으로 이관한다.');
  });

  it('긴 섹션: 줄 단위로 묶고, 앞 조각 끝 overlap 글자를 다음 조각 앞에', () => {
    const text = '첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다\n셋째 줄 계정 규정입니다';
    expect(splitLong(text, 30, 5)).toEqual(['첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다', '정입니다\n셋째 줄 계정 규정입니다']);
    expect(splitLong(text, 30, 0)).toEqual(['첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다', '셋째 줄 계정 규정입니다']);
    expect(splitLong('짧은 글', 30, 5)).toEqual(['짧은 글']);
  });

  it('# 줄과 빈 섹션은 버린다', () => {
    const body = '# 메모\n\n## 가\n첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다\n셋째 줄 계정 규정입니다\n\n## 빈 섹션\n\n## 나\n짧은 본문\n';
    expect(chunkDocument({ title: '메모', body }, 30, 5)).toEqual([
      { index: 0, section: '가', content: '[메모 > 가]\n첫째 줄 환불 규정입니다\n둘째 줄 배송 규정입니다' },
      { index: 1, section: '가', content: '[메모 > 가]\n정입니다\n셋째 줄 계정 규정입니다' },
      { index: 2, section: '나', content: '[메모 > 나]\n짧은 본문' },
    ]);
  });

  it('front matter 가 없으면 title = 파일 이름, access_role = agent', () => {
    const doc = parseMarkdown('faq_notes.md', '머리말 없는 글\n## A\nx\n');
    expect(doc).toMatchObject({ title: 'faq_notes', accessRole: 'agent', body: '머리말 없는 글\n## A\nx\n' });
    expect(chunkDocument(doc).map((c) => c.content)).toEqual(['[faq_notes > ]\n머리말 없는 글', '[faq_notes > A]\nx']);
  });
});
