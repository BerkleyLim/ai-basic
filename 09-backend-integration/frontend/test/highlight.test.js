import assert from 'node:assert/strict';
import { test } from 'node:test';
import { highlightSegments } from '../public/js/highlight.js';

const join = (segs) => segs.map((s) => s.text).join('');

test('위반이 없으면 전체가 한 구간', () => {
  assert.deepEqual(highlightSegments('안녕하세요', []), [{ text: '안녕하세요', rule: null }]);
});

test('evidence 위치를 rule 과 함께 표시하고, 이어 붙이면 원문 그대로', () => {
  const text = '고객센터 010-1234-5678 로 [회사명] 에 연락';
  const segs = highlightSegments(text, [
    { rule: 'invented_contact', evidence: '010-1234-5678' },
    { rule: 'placeholder', evidence: '[회사명]' },
  ]);
  assert.equal(join(segs), text);
  assert.deepEqual(segs.filter((s) => s.rule).map((s) => [s.rule, s.text]), [
    ['invented_contact', '010-1234-5678'],
    ['placeholder', '[회사명]'],
  ]);
});

test('같은 evidence 가 여러 번 나오면 모두 표시', () => {
  const segs = highlightSegments('[링크] 그리고 [링크]', [{ rule: 'placeholder', evidence: '[링크]' }]);
  assert.equal(segs.filter((s) => s.rule).length, 2);
});

test('겹치는 evidence 는 먼저 시작한(같으면 긴) 쪽만 — 글자가 두 번 나오지 않는다', () => {
  const text = '비밀번호를 알려주시면 확인';
  const segs = highlightSegments(text, [
    { rule: 'a', evidence: '알려주' },
    { rule: 'password_request', evidence: '비밀번호를 알려주' },
  ]);
  assert.equal(join(segs), text);
  assert.deepEqual(segs.filter((s) => s.rule).map((s) => s.rule), ['password_request']);
});

test('초안에 그대로 없는 evidence(foreign_script 처럼 모은 글자)·빈 evidence 는 표시하지 않는다', () => {
  const text = '감사합니다有问题';
  const segs = highlightSegments(text, [{ rule: 'foreign_script', evidence: '有问题其他' }, { rule: 'x', evidence: '' }]);
  assert.deepEqual(segs, [{ text, rule: null }]);
});

test('HTML 같은 글자도 그냥 글자로 남는다 (구간만 계산 — 화면은 textContent)', () => {
  const text = '<img src=x onerror=alert(1)> 안내';
  assert.equal(join(highlightSegments(text, [{ rule: 'r', evidence: '안내' }])), text);
});
