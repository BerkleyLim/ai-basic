// 상담원 화면 (step10) — 빌드 도구 없는 순수 JS (ES 모듈). 폐쇄망에서 npm 없이도 nginx 에 파일만 올리면 된다.
//
// 이 화면이 지키는 운영 원칙 (09 step 들에서 온 것):
//   - 초안은 **자동 발송하지 않는다**. 상담원이 고쳐서 "답변 등록" (step01·08)
//   - needsReview 면 걸린 부분을 표시하고, 확인 체크 전에는 등록 버튼을 막는다 (step08)
//   - 출처·주문 사실은 LLM 글이 아니라 백엔드가 붙인 목록을 보여 준다 (step04·07)
//   - 내부 참고(internalRefs)는 admin 일 때만, "고객에게 보내지 않음" 칸에 따로 (step07)
//   - LLM 출력은 textContent 로만 넣는다 (XSS — highlight.js 주석)

import { createApi } from './api.js';
import { highlightSegments } from './highlight.js';

const $ = (id) => document.getElementById(id);

const state = {
  ticketId: null,
  abort: null,        // 진행 중인 스트림을 멈추는 AbortController (화면 닫기·다른 문의 선택·멈추기 버튼)
  needsReview: false,
};

const api = createApi({ backend: () => $('backend').value, role: () => $('role').value });

// ── 작은 DOM 도우미 (innerHTML 을 쓰지 않는다) ─────────────────────
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function fillList(ul, items, empty) {
  ul.replaceChildren(...(items.length ? items : [el('li', empty, 'muted')]));
}

function show(id, visible) {
  $(id).hidden = !visible;
}

function showError(err) {
  const box = $('error');
  if (!err) {
    box.hidden = true;
    return;
  }
  // stage 가 있으면 운영자에게 "어디가 죽었나" 를 같이 보여 준다 (step06·07 의 503 stage)
  const stage = err.stage ? ` [stage: ${err.stage}]` : '';
  const status = err.status ? `${err.status} ` : '';
  box.textContent = `${status}${err.message}${stage}`;
  box.hidden = false;
}

const seconds = (ms) => `${(ms / 1000).toFixed(1)}s`;

// ── 헬스 (step09 readiness) ───────────────────────────────────────
async function refreshHealth() {
  const badge = $('health');
  try {
    const { ok, body } = await api.health();
    const checks = body?.checks ?? body?.components ?? {};
    badge.textContent = ok ? '준비됨' : '준비 안 됨';
    badge.className = `badge ${ok ? 'ok' : 'down'}`;
    badge.title = Object.entries(checks).map(([k, v]) => `${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n');
  } catch (err) {
    badge.textContent = '연결 안 됨';
    badge.className = 'badge down';
    badge.title = err.message;
  }
}

// ── 문의 목록 ────────────────────────────────────────────────────
async function loadTickets() {
  const ul = $('tickets');
  try {
    const tickets = await api.tickets();
    tickets.sort((a, b) => b.id - a.id);
    fillList(ul, tickets.map((t) => {
      const li = el('li');
      const btn = el('button', '', 'ticket');
      btn.type = 'button';
      btn.dataset.id = t.id;
      btn.append(el('span', `#${t.id} ${t.title}`, 'ticket-title'), el('span', t.status, `badge ${t.status.toLowerCase()}`));
      btn.append(el('span', t.customerName, 'muted'));
      if (t.id === state.ticketId) btn.classList.add('selected');
      btn.addEventListener('click', () => openTicket(t.id));
      li.append(btn);
      return li;
    }), '문의가 없습니다');
  } catch (err) {
    fillList(ul, [], `목록을 못 불러옴: ${err.message}`);
  }
}

// ── 문의 상세 ────────────────────────────────────────────────────
function resetDraftView() {
  state.abort?.abort();
  state.abort = null;
  state.needsReview = false;
  $('preview').replaceChildren();
  fillList($('sources'), [], '-');
  fillList($('facts'), [], '-');
  fillList($('internal-refs'), [], '-');
  ['internal', 'review', 'classification', 'cancel', 'ack-row'].forEach((id) => show(id, false));
  $('draft-meta').textContent = '';
  $('timing').textContent = '';
  $('ack').checked = false;
  showError(null);
}

async function openTicket(id) {
  resetDraftView();
  state.ticketId = id;
  document.querySelectorAll('.ticket').forEach((b) => b.classList.toggle('selected', Number(b.dataset.id) === id));
  try {
    const t = await api.ticket(id);
    $('t-title').textContent = `#${t.id} ${t.title}`;
    $('t-status').textContent = t.status;
    $('t-status').className = `badge ${t.status.toLowerCase()}`;
    $('t-meta').textContent = `${t.customerName} · ${new Date(t.createdAt).toLocaleString('ko-KR')}`;
    $('t-content').textContent = t.content;
    $('answer').value = t.answer ?? '';
    show('empty', false);
    show('detail', true);
    updateSubmit();
  } catch (err) {
    showError(err);
  }
}

// ── 분류 (step03) ────────────────────────────────────────────────
async function classify() {
  const box = $('classification');
  box.textContent = '분류 중…';
  show('classification', true);
  try {
    const c = await api.classify(state.ticketId);
    box.textContent = `분류: ${c.category} · 긴급도: ${c.urgency} — ${c.reason}`;
  } catch (err) {
    show('classification', false);
    showError(err);
  }
}

// ── 초안 스트림 (step02·07·08) ────────────────────────────────────
async function draft() {
  resetDraftView();
  const ticketId = state.ticketId;
  const abort = new AbortController();
  state.abort = abort;
  const preview = $('preview');
  const started = performance.now();
  let firstTokenAt = null;
  let text = '';

  $('draft').disabled = true;
  show('cancel', true);
  $('timing').textContent = '검색·생성 중…';

  try {
    await api.streamDraft(ticketId, {
      signal: abort.signal,
      onToken(token) {
        if (firstTokenAt === null) {
          // 화면이 잰 TTFT = 네트워크 + 프록시 + 검색 + LLM 첫 토큰. 서버 지표 llm_ttft_seconds 와 비교해 보면 프록시 버퍼링을 잡는다
          firstTokenAt = performance.now();
          $('timing').textContent = `첫 글자 ${seconds(firstTokenAt - started)}`;
        }
        text += token;
        preview.append(document.createTextNode(token));
      },
      onDone(d) {
        renderDone(text, d);
        $('timing').textContent = [
          firstTokenAt === null ? 'LLM 안 부름' : `첫 글자 ${seconds(firstTokenAt - started)}`,
          `전체 ${seconds(performance.now() - started)}`,
        ].join(' · ');
      },
      onError(e) {
        showError({ message: e?.message ?? '스트림 오류', stage: e?.stage });
        $('timing').textContent = '';
      },
    });
  } catch (err) {
    if (err.name === 'AbortError') {
      // 다른 문의를 골라서 멈춘 거면 새 화면을 건드리지 않는다
      if (state.ticketId === ticketId) $('timing').textContent = `멈춤 (${seconds(performance.now() - started)})`;
    } else {
      showError(err);
      $('timing').textContent = '';
    }
  } finally {
    if (state.abort === abort) state.abort = null;
    $('draft').disabled = false;
    show('cancel', false);
  }
}

function renderDone(text, d) {
  // 1) 미리보기: 가드레일 evidence 를 표시해서 다시 그린다 (textContent 만)
  const preview = $('preview');
  preview.replaceChildren(...highlightSegments(text, d.violations ?? []).map((s) => {
    if (!s.rule) return document.createTextNode(s.text);
    const mark = el('mark', s.text);
    mark.title = s.rule;
    return mark;
  }));

  // 2) 검토 표시 (step08) — 막지 않고 알린다
  state.needsReview = Boolean(d.needsReview);
  if (d.needsReview) {
    const lines = (d.violations ?? []).map((v) => `${v.rule}: "${v.evidence}"`);
    if (d.injectionSuspected) lines.unshift('문의에 지시 탈취 의심 문구가 있습니다 (injection)');
    $('review').textContent = `검토 필요 — ${lines.join(' / ')}`;
    show('review', true);
    show('ack-row', true);
  }

  // 3) 근거 (백엔드가 붙인 것)
  fillList($('sources'), (d.sources ?? []).map((s) => {
    const li = el('li', `${s.title} > ${s.section}`);
    li.title = s.sourceUri;
    return li;
  }), '근거 문서 없음');
  fillList($('facts'), (d.orderFacts ?? []).map((f) => el('li', f)), '주문 관련 아님');
  if ((d.internalRefs ?? []).length) {
    fillList($('internal-refs'), d.internalRefs.map((r) => el('li', r)), '-');
    show('internal', true);
  }

  // 4) 메타: 모델·토큰·검색어·가린 개인정보
  const meta = [
    d.model ? `모델 ${d.model}` : 'LLM 안 부름 (관련 문서 없음)',
    `토큰 입력 ${d.inputTokens} / 출력 ${d.outputTokens}`,
    `검색어 "${d.searchQuery}"`,
  ];
  if ((d.piiMasked ?? []).length) meta.push(`가린 개인정보: ${d.piiMasked.join(', ')}`);
  $('draft-meta').textContent = meta.join(' · ');

  // 5) 상담원이 고칠 수 있게 답변 칸에 옮긴다 (보내는 건 상담원)
  $('answer').value = text;
  updateSubmit();
}

function updateSubmit() {
  $('submit-answer').disabled = state.needsReview && !$('ack').checked;
}

async function submitAnswer(e) {
  e.preventDefault();
  try {
    await api.answer(state.ticketId, $('answer').value);
    await openTicket(state.ticketId);
    await loadTickets();
  } catch (err) {
    showError(err);
  }
}

// ── 새 문의 (고객 흉내) · 문서 검색 (확인용) ───────────────────────
async function createTicket(e) {
  e.preventDefault();
  const form = e.target;
  const body = Object.fromEntries(new FormData(form));
  try {
    const t = await api.createTicket(body);
    form.reset();
    await loadTickets();
    await openTicket(t.id);
  } catch (err) {
    alert(`등록 실패: ${err.message}`);
  }
}

async function searchDocuments(e) {
  e.preventDefault();
  const ul = $('search-results');
  try {
    const hits = await api.searchDocuments($('q').value);
    fillList(ul, hits.map((h) => el('li', `${h.score.toFixed(3)}  ${h.title} > ${h.section}`)), '결과 없음');
  } catch (err) {
    fillList(ul, [], `검색 실패: ${err.message}`);
  }
}

// ── 연결 ─────────────────────────────────────────────────────────
function switchBackend() {
  // 세 백엔드는 DB 스키마가 따로라 문의 번호가 서로 다르다 → 선택을 비운다
  resetDraftView();
  state.ticketId = null;
  show('detail', false);
  show('empty', true);
  refreshHealth();
  loadTickets();
}

$('backend').addEventListener('change', switchBackend);
$('role').addEventListener('change', resetDraftView);
$('reload').addEventListener('click', loadTickets);
$('classify').addEventListener('click', classify);
$('draft').addEventListener('click', draft);
$('cancel').addEventListener('click', () => state.abort?.abort());
$('ack').addEventListener('change', updateSubmit);
$('answer-form').addEventListener('submit', submitAnswer);
$('new-ticket').addEventListener('submit', createTicket);
$('search-form').addEventListener('submit', searchDocuments);
window.addEventListener('beforeunload', () => state.abort?.abort());

refreshHealth();
loadTickets();
setInterval(refreshHealth, 15000);
