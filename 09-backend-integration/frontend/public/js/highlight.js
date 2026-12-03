// 초안에서 가드레일이 걸린 부분(evidence)을 찾아 "검토 표시" 할 구간으로 나눈다 (순수 함수 — DOM 을 모른다).
//
// 왜 innerHTML 로 <mark> 를 끼워 넣지 않나:
//   LLM 출력도 **사용자 입력처럼 믿을 수 없는 글**이다. 고객이 문의에 "<img src=x onerror=...>" 를 쓰고
//   LLM 이 그걸 초안에 그대로 옮기면, innerHTML 은 그걸 실행한다 (XSS). 그래서 구간만 계산하고
//   화면에는 textContent 로만 넣는다 (app.js). Spring 템플릿이 기본으로 이스케이프하는 것과 같은 이유.
//
// evidence 가 초안에 글자 그대로 있을 때만 표시된다. foreign_script 는 evidence 가 "찾은 글자들을 이어 붙인 것"이라
// 보통 그대로는 없다 → 표시 대신 위반 목록에서만 보인다 (규칙을 화면에 다시 구현하지 않는다: 판정은 백엔드 한 곳에서).

/**
 * @param {string} text 초안 전체
 * @param {{rule: string, evidence: string}[]} violations
 * @returns {{text: string, rule: string | null}[]} 이어 붙이면 원래 text 와 같다
 */
export function highlightSegments(text, violations) {
  const ranges = [];
  for (const { rule, evidence } of violations) {
    if (!evidence) continue;
    let from = 0;
    for (;;) {
      const at = text.indexOf(evidence, from);
      if (at < 0) break;
      ranges.push({ start: at, end: at + evidence.length, rule });
      from = at + evidence.length;
    }
  }
  // 앞에서부터, 같은 위치면 긴 것 먼저. 겹치면 먼저 잡힌 구간을 남긴다
  ranges.sort((a, b) => a.start - b.start || b.end - a.end);
  const segments = [];
  let pos = 0;
  for (const r of ranges) {
    if (r.start < pos) continue;
    if (r.start > pos) segments.push({ text: text.slice(pos, r.start), rule: null });
    segments.push({ text: text.slice(r.start, r.end), rule: r.rule });
    pos = r.end;
  }
  if (pos < text.length) segments.push({ text: text.slice(pos), rule: null });
  return segments;
}
