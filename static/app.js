'use strict';

const $ = id => document.getElementById(id);

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
  return el;
}

const FIELDS = {
  IN: ['price', 'months', 'fee', 'bank_rate', 'monthly_payment', 'cash_discount'],
  US: ['price', 'months', 'interest_type', 'apr', 'monthly_payment', 'fee', 'cash_discount'],
};
const LABELS = {
  price: 'Price', months: 'Months to pay', fee: 'Processing fee', bank_rate: 'Bank’s yearly interest rate',
  apr: 'APR if the promotion is missed', interest_type: 'Interest if a balance is left', cash_discount: 'Discount for paying now',
  monthly_payment: 'Monthly payment', alt_choice: 'What the money would otherwise do', alt_rate: 'Your yearly rate on that money',
  alt_savings: 'Savings rate you would give up', alt_borrow: 'Rate if you borrow', alt_card: 'Card balance rate',
};
const QUESTIONS = {
  alt_choice: 'If you paid now, what would you otherwise do with the money: use savings, borrow, or carry a card balance?',
  fee: 'How much is the processing fee?',
  bank_rate: 'What yearly interest rate does your bank charge on this EMI?',
  apr: 'What APR applies if the promotion ends with a balance left?',
  interest_type: 'If a balance is left at the end, is interest charged back to the start (deferred) or waived?',
  cash_discount: 'How much less would you pay if you paid in full now?',
  monthly_payment: 'How much will you pay each month?',
};
const CHOICES = {
  alt_choice: [['savings', 'Use savings'], ['borrow', 'Borrow'], ['card', 'Carry a card balance']],
  interest_type: [['deferred', 'Deferred'], ['waived', 'Waived']],
};
const RATES = ['bank_rate', 'apr', 'alt_rate', 'alt_savings', 'alt_borrow', 'alt_card'];

const state = {
  offer: null, answers: {}, skipped: new Set(), overrides: {}, result: null,
  baseline: null, scale: 0, assumptions: null, seq: 0, sample: null, busy: false,
};

const market = () => state.offer.market;
const num = v => typeof v === 'number' && Number.isFinite(v);

function money(v) {
  if (!num(v)) return 'unknown';
  if (Math.abs(v) < 0.005) v = 0;
  const us = market() === 'US';
  const digits = us && Math.abs(v) < 100 && !Number.isInteger(v) ? 2 : 0;
  return new Intl.NumberFormat(us ? 'en-US' : 'en-IN', {
    style: 'currency', currency: us ? 'USD' : 'INR', minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format(v);
}
const percent = v => num(v) ? (Math.round(v * 10000) / 100) + '%' : 'unknown';
const round = v => Math.round(v * 1e6) / 1e6;

function show(name, v) {
  if (v === null || v === undefined) return 'unknown';
  if (CHOICES[name]) return (CHOICES[name].find(c => c[0] === v) || [v, v])[1];
  if (RATES.includes(name)) return percent(v);
  if (name === 'months') return String(v);
  return num(v) ? money(v) : String(v);
}

function fail(message) {
  $('error').textContent = message || '';
  $('error').hidden = !message;
  if (message) $('error').scrollIntoView({ block: 'nearest' });
}

function clearFieldError(control) {
  const id = control.id + '-err';
  control.removeAttribute('aria-invalid');
  if ($(id)) $(id).remove();
  const rest = (control.getAttribute('aria-describedby') || '').split(' ').filter(x => x && x !== id).join(' ');
  if (rest) control.setAttribute('aria-describedby', rest);
  else control.removeAttribute('aria-describedby');
}

function fieldError(control, message, box) {
  clearFieldError(control);
  const id = control.id + '-err';
  box.append(h('p', { class: 'field-error', id, role: 'alert' }, message));
  control.setAttribute('aria-invalid', 'true');
  control.setAttribute('aria-describedby', ((control.getAttribute('aria-describedby') || '') + ' ' + id).trim());
}

function showInvalid(control) {
  control.focus({ preventScroll: true });
  control.scrollIntoView({ block: 'center' });
}
const announce = text => { $('live').textContent = text; };
const spoken = () => $('headline').textContent + '. ' + $('headline-detail').textContent;

async function api(url, options) {
  let res;
  try { res = await fetch(url, options); }
  catch { throw new Error('Could not reach the server.'); }
  const body = await res.json().catch(() => null);
  if (!res.ok || body === null) {
    const d = body && body.detail;
    const text = typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => x.msg).join('; ') : 'Request failed (' + res.status + ').';
    throw Object.assign(new Error(text), { status: res.status });
  }
  return body;
}

/* ---- the offer and its blanks ---- */

function loadOffer(data, imageUrl) {
  state.seq++;
  $('quick-notice').textContent = data.notice || '';
  $('quick-notice').hidden = !data.notice;
  state.offer = { market: data.market, fields: data.fields || {}, adText: data.ad_text, imageUrl };
  Object.assign(state, { answers: {}, skipped: new Set(), overrides: {}, result: null, baseline: null, scale: 0 });
  announce('');
  $('output').hidden = true;
  $('waiting').hidden = false;
  $('confirm').disabled = false;
  $('confirm-top').disabled = false;
  fail('');
  renderAd();
  renderSlots();
  renderAssumptionForm();
}

function renderAd() {
  const { adText, fields, imageUrl } = state.offer;
  const box = $('ad-copy');
  box.textContent = '';
  if (adText === null || adText === undefined) {
    box.append(imageUrl ? h('img', { src: imageUrl, alt: 'Your uploaded offer screenshot' }) : 'Screenshot offer');
    return;
  }
  const spans = [];
  for (const f of Object.values(fields)) {
    const s = f && f.snippet;
    const at = s ? adText.indexOf(s) : -1;
    if (at >= 0) spans.push([at, at + s.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  let pos = 0;
  for (const [a, b] of spans) {
    if (b <= pos) continue;
    const start = Math.max(a, pos);
    box.append(adText.slice(pos, start), h('mark', {}, adText.slice(start, b)));
    pos = b;
  }
  box.append(adText.slice(pos));
}

function toInput(name, v) {
  if (v === null || v === undefined) return '';
  return RATES.includes(name) ? String(round(v * 100)) : String(v);
}

function fromInput(name, text) {
  if (text === '') return null;
  if (CHOICES[name]) return text;
  const bare = text.replace(/[,\s₹$%]/g, '');
  if (bare === '' || (!RATES.includes(name) && text.includes('%'))) return NaN;
  const n = Number(bare);
  if (!Number.isFinite(n) || n < 0) return NaN;
  return RATES.includes(name) ? round(n / 100) : n;
}

function renderSlots() {
  $('slots').textContent = '';
  for (const name of FIELDS[market()]) {
    const field = state.offer.fields[name] || { status: 'missing', value: null, snippet: null };
    const id = 'f-' + name;
    const common = { id, name, 'aria-describedby': id + '-src' };
    let control;
    if (CHOICES[name]) {
      control = h('select', common, h('option', { value: '' }, 'not stated'),
        CHOICES[name].map(([v, t]) => h('option', { value: v }, t)));
    } else {
      control = h('input', { ...common, type: 'text', inputmode: 'decimal', autocomplete: 'off', placeholder: 'not stated' });
    }
    if (field.status === 'stated') control.value = toInput(name, field.value);
    control.addEventListener('input', () => edited(name));
    const unit = RATES.includes(name) ? '% a year' : ['price', 'fee', 'cash_discount', 'monthly_payment'].includes(name) ? (market() === 'US' ? '$' : '₹') : '';
    const blank = h('div', { class: 'blank' },
      unit === '$' || unit === '₹' ? h('span', { 'aria-hidden': 'true' }, unit) : null,
      control,
      unit === '% a year' ? h('span', {}, '%') : null);
    const labelUnit = unit ? h('span', { class: 'vh' }, unit === '% a year' ? ', percent a year' : unit === '$' ? ', dollars' : ', rupees') : null;
    $('slots').append(h('div', { class: 'slot', id: id + '-slot', 'data-state': field.status },
      h('div', { class: 'slot-line' }, h('label', { for: id }, LABELS[name], labelUnit), blank),
      h('p', { class: 'source', id: id + '-src' })));
    describeSlot(name);
  }
}

function describeSlot(name) {
  const field = state.offer.fields[name] || { status: 'missing' };
  const control = $('f-' + name);
  const slot = $('f-' + name + '-slot');
  const src = $('f-' + name + '-src');
  src.textContent = '';
  const quote = field.snippet ? [' The ad says: ', h('q', {}, field.snippet)] : [];
  const value = fromInput(name, control.value);
  let status, tag, extra = [];
  if (name in state.answers) {
    status = 'answer'; tag = 'Your answer';
  } else if (field.status === 'stated' && value === field.value) {
    status = 'stated'; tag = 'In the ad'; extra = quote;
  } else if (value !== null) {
    status = 'edited'; tag = 'You entered';
    extra = quote;
  } else if (field.status === 'ambiguous') {
    status = 'ambiguous'; tag = 'Unclear'; extra = [...quote];
    if (field.value !== null && field.value !== undefined) {
      extra.push(h('button', {
        type: 'button',
        onclick: () => { control.value = toInput(name, field.value); edited(name); control.focus(); },
      }, 'Use ' + show(name, field.value)));
    }
  } else if (field.status === 'stated') {
    status = 'missing'; tag = 'Blank'; extra = [' You cleared this.', ...quote];
  } else {
    status = 'missing'; tag = 'Missing'; extra = [' The ad does not say.'];
  }
  slot.dataset.state = status;
  src.append(h('b', {}, tag), ...extra);
  renderQuick();
}

function renderQuick() {
  const known = [], blank = [];
  for (const name of FIELDS[market()]) {
    const control = $('f-' + name);
    if (!control) return;
    const field = state.offer.fields[name] || { status: 'missing' };
    const answered = name in state.answers;
    const v = answered ? state.answers[name] : fromInput(name, control.value);
    if (v === null) { blank.push(LABELS[name] + (field.status === 'ambiguous' ? ' (unclear)' : '')); continue; }
    const from = answered ? ' (your answer)' : field.status === 'stated' && field.value === v ? '' : ' (you entered)';
    known.push(h('li', {}, LABELS[name] + ': ', h('strong', {}, Number.isNaN(v) ? control.value : show(name, v)), from));
  }
  $('quick-known').replaceChildren(...known);
  $('quick-blank').textContent = blank.length ? 'Blank, so unknown (not zero): ' + blank.join(', ') + '.' : 'No blanks.';
  $('quick').hidden = false;
}

function edited(name) {
  delete state.answers[name];
  state.skipped.delete(name);
  clearFieldError($('f-' + name));
  describeSlot(name);
  state.seq++;
  if (state.result) {
    state.result = null;
    state.baseline = null;
    state.scale = 0;
    $('stale').hidden = false;
    $('fresh').hidden = true;
    lockAssumptions();
    announce($('stale').textContent);
  }
}

function readOffer() {
  const terms = {};
  let price, months;
  const bad = [];
  for (const name of FIELDS[market()]) {
    const control = $('f-' + name);
    let v = name in state.answers ? null : fromInput(name, control.value);
    let invalid = Number.isNaN(v);
    if (name === 'price') {
      price = v;
      invalid = !(v > 0) || v > 1e12;
    } else if (name === 'months') {
      months = v;
      invalid = !(Number.isInteger(v) && v > 0) || v > 120;
    } else terms[name] = v;
    clearFieldError(control);
    if (invalid) {
      fieldError(control, name === 'price' ? 'Enter a price above zero, up to 1,000,000,000,000.'
        : name === 'months' ? 'Enter the number of months, a whole number from 1 to 120.'
          : 'Enter a number of zero or more' + (RATES.includes(name) ? '' : ', without %') + ', or leave it empty.', $('f-' + name + '-slot'));
      bad.push(control);
    }
  }
  if (bad.length) {
    fail('');
    showInvalid(bad[0]);
    return null;
  }
  return { market: market(), price, months, terms };
}

/* ---- calculation ---- */

function setBusy(busy) {
  for (const b of [$('confirm'), $('confirm-top'), ...document.querySelectorAll('#question button, #answered button, #assume-form button')]) {
    if (!b) continue;
    b.disabled = busy;
    b.setAttribute('aria-disabled', String(busy));
  }
  if (!busy) lockAssumptions();
}

async function calculate(focusTarget) {
  if (state.busy) return false;
  const offer = readOffer();
  if (!offer) return false;
  state.busy = true;
  setBusy(true);
  const seq = ++state.seq;
  let outcome = 'error';
  try {
    const result = await api('/api/evaluate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...offer, known: state.answers, overrides: state.overrides }),
    });
    outcome = seq === state.seq ? 'ok' : 'superseded';
    if (outcome === 'ok') {
      state.result = result;
      state.used = offer;
      fail('');
    }
  } catch (e) {
    if (seq === state.seq) fail(e.message);
    outcome = seq === state.seq ? 'error' : 'superseded';
  } finally {
    state.busy = false;
    setBusy(false);
  }
  if (outcome === 'superseded') return 'superseded';
  if (outcome !== 'ok') return false;
  renderResult();
  if (focusTarget) {
    const el = $(focusTarget);
    el.focus({ preventScroll: true });
    if (focusTarget === 'headline') el.scrollIntoView({ block: 'start' });
  }
  return true;
}

function numButton(text, label, which) {
  return h('button', {
    type: 'button', class: 'num', 'aria-haspopup': 'dialog',
    'aria-label': text + ', ' + label + '. Show cash flows and source',
    onclick: e => { e.currentTarget.focus({ preventScroll: true }); openDetail(label, text, which); },
  }, text);
}

function span(lo, hi, fmt, label) {
  if (fmt(lo) === fmt(hi)) return [numButton(fmt(lo), label, 'mid')];
  return [numButton(fmt(lo), 'lowest ' + label, 'low'), ' to ', numButton(fmt(hi), 'highest ' + label, 'high')];
}

// the lead is the short verdict; the detail says what was and was not counted
function headline(r) {
  const cost = () => span(r.cost_min, r.cost_max, money, 'extra cost of the plan');
  const apr = num(r.apr_min) && num(r.apr_max)
    ? [' (nominal APR ', ...span(r.apr_min, r.apr_max, percent, 'nominal APR'), ')'] : [];
  const open = (r.unknowns || []).length > 0 || Object.keys(r.assumptions_used || {}).length > 0;
  const free = money(r.cost_max) === money(0);
  const before = free
    ? ['Before counting what your money could earn, the plan adds no charges and loses no discount', ...apr, '.']
    : ['Before counting what your money could earn, charges and lost discount are ', ...cost(), ...apr, '.'];
  const after = text => [...before, ' After counting it, ' + text + (open ? ' for every value tested in what is still open.' : ' when these terms apply.')];
  const lead = text => [text + (open ? ' in every case tested' : '')];
  if (r.verdict === 'pay_now') {
    const who = 'paying now costs ' + (r.advantage_min <= 0.005 ? 'the same or less' : 'less');
    return { lead: lead(nice(who)), detail: after(who) };
  }
  if (r.verdict === 'plan') {
    const who = 'paying over time costs ' + (r.advantage_max >= -0.005 ? 'the same or less' : 'less');
    return { lead: lead(nice(who)), detail: after(who) };
  }
  if (r.verdict === 'same') return { lead: lead('Both ways cost about the same'), detail: after('both ways cost about the same') };
  const extra = free ? ['The plan adds no charges']
    : ['The plan ' + (money(r.cost_min) === money(r.cost_max) ? 'costs ' : 'could cost '), ...cost(), ' extra'];
  return {
    lead: ['Can’t tell yet. ', ...extra],
    detail: [free ? 'No discount is lost either' : 'That is charges and lost discount', ...apr,
      ', before counting what your money could earn. After counting it, either way could cost less.'],
  };
}

function renderBreakEven(r) {
  const box = $('breakeven');
  box.textContent = '';
  if (r.verdict !== 'cant_tell' || !num(r.break_even_min) || !num(r.break_even_max) || r.discount_min === r.discount_max) return;
  const lo = r.break_even_min, hi = r.break_even_max;
  const b = (v, label, which) => numButton(money(v), label, which);
  let text;
  if (hi < 0) text = ['Paying now costs less even with no discount, in every combination tested.'];
  else if (money(lo) === money(hi)) text = ['Paying now costs less if the discount for paying now is more than ', b(hi, 'break-even discount', 'mid'), '.'];
  else if (lo <= 0) text = ['Paying now costs less in every combination if the discount for paying now is more than ', b(hi, 'highest break-even discount', 'high'),
    '. Below that, it depends on what is still open.'];
  else text = ['Paying now costs less in every combination if the discount for paying now is more than ', b(hi, 'highest break-even discount', 'high'),
    '. Under ', b(lo, 'lowest break-even discount', 'low'), ' it does not. In between, it depends on what is still open.'];
  if (hi >= 0 && hi > r.discount_max + 0.005) text.push(' That is above the largest discount assumed here (' + money(r.discount_max) + '), so no combination tested reaches it.');
  box.append(h('div', { class: 'breakeven' }, h('h3', {}, 'The discount that would settle it'), h('p', {}, text)));
}

const SVG = 'http://www.w3.org/2000/svg';
function s(tag, attrs, ...kids) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  el.append(...kids);
  return el;
}

const BARS = [
  { key: 'charges', label: 'Charges (interest, fees, tax)', colour: '#a8231b' },
  { key: 'discount', label: 'Discount you give up', colour: '#1c478f' },
  { key: 'cost', label: 'Total', colour: '#17150f' },
];

function buildBars() {
  return BARS.map(({ key, label, colour }) => {
    const pattern = s('pattern', { id: 'hatch-' + key, width: 6, height: 6, patternUnits: 'userSpaceOnUse', patternTransform: key === 'discount' ? 'rotate(-45)' : 'rotate(45)' },
      s('rect', { width: 6, height: 6, fill: '#fffdf7' }), s('rect', { width: 2.5, height: 6, fill: colour }));
    const solid = s('rect', { y: 5, height: 16, fill: colour, x: '0%', width: '0%' });
    const range = s('rect', { y: 5, height: 16, fill: `url(#hatch-${key})`, stroke: colour, 'stroke-width': 1.5, x: '0%', width: '0%' });
    const ghost = s('rect', { y: 1.5, height: 23, fill: 'none', stroke: '#17150f', 'stroke-width': 1, 'stroke-dasharray': '4 3', x: '0%', width: '0%' });
    const svg = s('svg', { 'aria-hidden': 'true', focusable: 'false' }, s('defs', {}, pattern),
      s('line', { x1: 0, x2: '100%', y1: 25, y2: 25, stroke: '#7d7563' }), solid, range, ghost);
    const value = h('span');
    const row = h('div', { class: 'bar-row' + (key === 'cost' ? ' total' : ''), id: 'bar-' + key },
      h('div', { class: 'bar-label' }, h('span', {}, label), value), svg);
    $('bars').append(row);
    return { key, label, solid, range, ghost, value };
  });
}
let bars;

function renderBars(r) {
  bars = bars || buildBars();
  state.baseline = state.baseline || r;
  state.scale = Math.max(state.scale, r.cost_max, r.charges_max, r.discount_max, 1);
  const pct = v => (Math.max(0, v) / state.scale * 99).toFixed(3) + '%';
  const place = (el, from, to) => {
    el.style.x = pct(from);
    el.style.width = pct(to - from);
    el.style.display = to - from > 0 ? '' : 'none';
  };
  for (const bar of bars) {
    const lo = r[bar.key + '_min'], hi = r[bar.key + '_max'];
    place(bar.solid, 0, lo);
    place(bar.range, lo, hi);
    const was = [state.baseline[bar.key + '_min'], state.baseline[bar.key + '_max']];
    place(bar.ghost, was[0], was[1]);
    if (was[0] === lo && was[1] === hi) bar.ghost.style.display = 'none';
    bar.value.textContent = '';
    bar.value.append(...span(lo, hi, money, bar.label.toLowerCase()));
  }
}

const termOf = u => typeof u === 'string' ? u : u.term;

function nextQuestion(r) {
  if (r.question && !state.skipped.has(r.question.term)) return { term: r.question.term, best: true };
  if (!r.question && r.verdict !== 'cant_tell') return null;
  const term = (r.unknowns || []).map(termOf).find(t => !state.skipped.has(t) && QUESTIONS[t]);
  return term ? { term, best: false } : null;
}

function why(q, when) {
  if (q.reduction > 1e-9) return when + ' because, of the open blanks, it is the one most likely to change the answer.';
  if (q.width_reduction >= 0.005) return when + ' because it would narrow the cost range.';
  return when + ': a blank that is still open.';
}

function renderQuestion(r) {
  const box = $('question');
  box.textContent = '';
  const q = nextQuestion(r);
  const skipped = [...state.skipped];
  if (!q) {
    let text;
    const unused = FIELDS[market()].filter(n => state.used.terms[n] === null && !(n in state.answers)).map(n => LABELS[n]);
    const filled = unused.length ? 'Still blank, but not used in this calculation: ' + unused.join(', ') + '.' : 'Every blank is filled.';
    if (skipped.length) text = 'No more questions. The range stays as wide as what you don’t know: ' + skipped.map(t => LABELS[t] || t).join(', ') + '.';
    else if (r.verdict === 'cant_tell' && !(r.unknowns || []).length) text = filled + ' The rate on your money is still a range, and the answer changes within it. Set low and high to your own rate under Assumed ranges below.';
    else if ((r.unknowns || []).length) text = 'No question left that would change the picture much.';
    else text = filled;
    box.append(h('h3', { id: 'q-title', tabindex: '-1' }, r.verdict === 'cant_tell' ? 'Can’t tell yet' : 'No more questions'), h('p', {}, text));
    if (skipped.length) box.append(h('button', {
      type: 'button', onclick: () => { state.skipped.clear(); renderQuestion(r); $('q-title').focus(); },
    }, 'Ask me those again'));
    return;
  }
  const { term } = q;
  const open = (r.unknowns || []).length;
  box.append(h('h3', { id: 'q-title', tabindex: '-1' }, QUESTIONS[term] || LABELS[term] || term),
    h('p', { class: 'why' }, why(q.best ? r.question : {}, Object.keys(state.answers).length || state.skipped.size ? 'Asked next' : 'Asked first'),
      ' ' + open + (open === 1 ? ' question' : ' questions') + ' still open, this one included.'));
  const idk = h('button', {
    type: 'button', class: 'idk',
    onclick: () => { state.skipped.add(term); renderQuestion(r); $('q-title').focus(); announce('Skipped. ' + $('q-title').textContent); },
  }, 'I don’t know');
  if (CHOICES[term]) {
    box.append(h('div', { class: 'choices', role: 'group', 'aria-labelledby': 'q-title' },
      CHOICES[term].map(([v, t]) => h('button', { type: 'button', onclick: () => answer(term, v) }, t)), idk));
    return;
  }
  const rate = RATES.includes(term);
  const input = h('input', { id: 'q-input', type: 'text', inputmode: 'decimal', autocomplete: 'off', oninput: () => clearFieldError(input) });
  box.append(h('form', {
    class: 'answer-row', novalidate: true,
    onsubmit: e => {
      e.preventDefault();
      const v = fromInput(term, input.value.trim());
      if (v === null || Number.isNaN(v)) { fieldError(input, 'Enter a number of zero or more, or choose “I don’t know”.', e.target); showInvalid(input); return; }
      answer(term, v);
    },
  }, h('label', { for: 'q-input' }, rate ? 'Percent a year' : 'Amount in ' + (market() === 'US' ? 'dollars' : 'rupees'), input),
    h('button', { type: 'submit' }, 'Answer'), idk));
}

const VERDICTS = { pay_now: 'Paying now costs less', plan: 'Paying over time costs less', same: 'About the same', cant_tell: 'Can’t tell yet' };

function verdictLabel(r) {
  if (r.verdict === 'pay_now' && r.advantage_min <= 0.005) return 'Paying now costs the same or less';
  if (r.verdict === 'plan' && r.advantage_max >= -0.005) return 'Paying over time costs the same or less';
  return VERDICTS[r.verdict];
}

function renderChange(was, now) {
  const same = k => Math.abs(was[k] - now[k]) < 0.005;
  const costSame = ['cost_min', 'cost_max', 'charges_min', 'charges_max', 'discount_min', 'discount_max'].every(same);
  const sideSame = same('advantage_min') && same('advantage_max');
  const note = !costSame ? 'The cost range changed. Dashed outlines show it before your answers.'
    : sideSame ? 'Cost unchanged by this answer.' : 'Cost unchanged; this affects which way is cheaper.';
  const top = Math.max(...[was, now].flatMap(r => [Math.abs(r.advantage_min), Math.abs(r.advantage_max)]), 1);
  const row = (r, label, fill) => {
    const from = 50 + r.advantage_min / top * 49, to = 50 + r.advantage_max / top * 49;
    return h('div', { class: 'side-row' }, h('span', {}, label + ': ', h('strong', {}, verdictLabel(r))),
      s('svg', { 'aria-hidden': 'true', focusable: 'false' },
        s('line', { x1: '50%', x2: '50%', y1: 0, y2: 18, stroke: '#17150f', 'stroke-width': 2 }),
        s('rect', { y: 4, height: 10, x: from + '%', width: Math.max(to - from, 0.8) + '%', fill, stroke: '#17150f', 'stroke-width': 1.5 })));
  };
  $('change').append(h('p', {}, h('strong', {}, note)), row(was, 'Before', '#fffdf7'), row(now, 'Now', '#17150f'),
    h('p', { class: 'side-axis', 'aria-hidden': 'true' }, h('span', {}, '← paying over time cheaper'), h('span', {}, 'paying now cheaper →')));
  announce(note + ' Before: ' + verdictLabel(was) + '. Now: ' + verdictLabel(now) + '.');
}

// how the tested cases divide between the two choices, before and after the last answer
function sides(r) {
  const n = r.n_scenarios, now = Math.round(r.share_pay_now * n), plan = Math.round(r.share_plan * n);
  return { n, now, plan, tie: n - now - plan };
}

function renderSplit(r, before) {
  const box = $('split');
  box.textContent = '';
  if (!num(r.share_pay_now) || !num(r.share_plan) || r.n_scenarios < 2) return;
  const c = sides(r);
  const words = x => 'paying now ' + x.now + ', plan ' + x.plan + (x.tie ? ', no difference ' + x.tie : '') + ' of ' + x.n;
  const width = v => (v / c.n * 100) + '%';
  box.append(h('p', { class: 'split-count' }, 'Cheaper in: ', h('strong', {}, words(c))),
    s('svg', { 'aria-hidden': 'true', focusable: 'false' },
      s('rect', { x: 0, y: 1, height: 12, width: width(c.now), fill: '#17150f' }),
      s('rect', { x: width(c.now + c.tie), y: 1, height: 12, width: width(c.plan), fill: '#fffdf7', stroke: '#17150f', 'stroke-width': 1.5 })),
    h('p', { class: 'split-note' }, 'Share of assumed cases, not a probability.' + (before && before.n_scenarios > 1 ? ' Before this answer: ' + words(sides(before)) + '.' : '')));
}

// keep the verdict, the split and the next question on screen together
function showVerdict() {
  const { top, bottom } = $('headline').getBoundingClientRect();
  if (top < 0 || bottom > window.innerHeight / 2) $('headline').scrollIntoView({ block: 'start' });
}

async function answer(term, value) {
  if (state.busy) return;
  const before = state.result;
  state.answers[term] = value;
  const control = $('f-' + term);
  if (control) control.value = toInput(term, value);
  const outcome = await calculate();
  if (outcome === 'superseded') return;
  if (!outcome) {
    delete state.answers[term];
    if (control) control.value = '';
    return;
  }
  if (control) describeSlot(term);
  $('q-title').focus({ preventScroll: true });
  renderChange(before, state.result);
  renderSplit(state.result, before);
  showVerdict();
}

function renderAnswered() {
  const box = $('answered');
  box.textContent = '';
  const entries = Object.entries(state.answers);
  if (!entries.length) return;
  box.append(h('h3', { class: 'vh' }, 'Your answers'), h('ul', { class: 'answered' }, entries.map(([term, v]) =>
    h('li', {}, h('span', {}, (LABELS[term] || term) + ': ',
      h('strong', {}, CHOICES[term] ? show(term, v) : numButton(show(term, v), LABELS[term] || term, 'mid'))),
      h('button', {
        type: 'button', 'aria-label': 'Undo your answer for ' + (LABELS[term] || term),
        onclick: async () => {
          if (state.busy) return;
          const previous = state.answers[term];
          const control = $('f-' + term);
          delete state.answers[term];
          if (control) { control.value = ''; describeSlot(term); }
          state.baseline = null;
          const outcome = await calculate();
          if (outcome === true) {
            $('q-title').focus({ preventScroll: true });
            showVerdict();
          } else if (outcome === false) {
            state.answers[term] = previous;
            if (control) { control.value = toInput(term, previous); describeSlot(term); }
          }
        },
      }, 'Undo')))));
}

function renderResult() {
  const r = state.result;
  $('waiting').hidden = true;
  $('output').hidden = false;
  $('stale').hidden = true;
  $('fresh').hidden = false;
  $('change').textContent = '';
  const { lead, detail } = headline(r);
  $('headline').textContent = '';
  $('headline').append(...lead);
  $('headline-detail').textContent = '';
  $('headline-detail').append(...detail);
  const warnings = $('warnings');
  warnings.textContent = '';
  if (Array.isArray(r.warnings) && r.warnings.length > 0) {
    warnings.append(...r.warnings.map(w => h('p', {}, w)));
    warnings.hidden = false;
  } else {
    warnings.hidden = true;
  }
  renderSplit(r);
  renderBreakEven(r);
  renderBars(r);
  renderQuestion(r);
  renderAnswered();
  lockAssumptions();
  const share = $('share');
  share.textContent = '';
  if (num(r.share_pay_now) && r.n_scenarios > 1) {
    share.append('Paying now came out cheaper in ', numButton(Math.round(r.share_pay_now * 100) + '%', 'share of combinations where paying now is cheaper', 'mid'),
      ' of ' + r.n_scenarios + ' combinations tested. ' + (r.weighting || ''));
  }
  announce(spoken());
}

/* ---- sources and cash flows ---- */

function entries() {
  const used = state.result.assumptions_used || {};
  if (Array.isArray(used)) return Object.fromEntries(used.map(e => [e.term, e]));
  return used;
}

function provenance(e) {
  if (e.status === 'edited by you') return ['Status: edited by you, no source for these values. '];
  const url = /^https?:\/\//i.test(e.source_url || '') ? e.source_url : null;
  return ['Status: ' + (e.status || 'unverified') + '. ',
    url ? ['Source: ', h('a', { href: url, rel: 'noopener noreferrer', target: '_blank' }, url), '. '] : 'No source link. '];
}

function rangeText(e) {
  const f = v => e.unit === 'money' ? money(v) : percent(v) + (e.unit === 'fraction_of_price' ? ' of price' : ' a year');
  return f(e.low) + ' to ' + (e.high === null ? 'the price divided by the months' : f(e.high));
}

function sourceList() {
  const items = [];
  const used = state.used;
  const given = { price: used.price, months: used.months, ...used.terms };
  for (const [name, v] of Object.entries(given)) {
    if (v === null) continue;
    const field = state.offer.fields[name];
    const fromAd = field && field.status === 'stated' && field.value === v;
    items.push(h('li', {}, h('strong', {}, LABELS[name] + ': ' + show(name, v)), '. ',
      fromAd ? ['From the ad: ', h('q', {}, field.snippet || 'no snippet')] : 'You entered this.'));
  }
  for (const [name, v] of Object.entries(state.answers)) {
    items.push(h('li', {}, h('strong', {}, (LABELS[name] || name) + ': ' + show(name, v)), '. Your answer.'));
  }
  for (const [name, e] of Object.entries(entries())) {
    if (given[name] !== null && given[name] !== undefined) continue;
    if (name in state.answers) continue;
    items.push(h('li', {}, h('strong', {}, (LABELS[name] || name) + ': ' + rangeText(e)), '. Assumption. ', ...provenance(e).flat(),
      (e.date ? 'Entered ' + e.date + '. ' : '') + (e.note || '')));
  }
  return h('ul', { class: 'sources' }, items);
}

const nice = k => (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, ' ');
const cell = (key, v) => !num(v) ? String(v) : key === 'month' ? String(v) : money(v);

function flowBlock(ex) {
  const inputs = ex.inputs || ex.values || Object.fromEntries(Object.entries(ex).filter(([k]) => k !== 'outflows' && k !== 'rows'));
  const outflows = ex.outflows || [];
  const rows = ex.rows && ex.rows.length
    ? ex.rows.map((row, i) => 'outflow' in row ? row : { ...row, outflow: outflows[i] })
    : outflows.map((o, i) => ({ month: i + 1, outflow: o }));
  const cols = rows.length ? Object.keys(rows[0]) : [];
  const line = Object.entries(inputs).filter(([, v]) => v !== null && typeof v !== 'object')
    .map(([k, v]) => (LABELS[k] || nice(k)) + ': ' + (LABELS[k] ? show(k, v) : num(v) ? String(round(v)) : v)).join('; ');
  const total = (ex.outflows || []).reduce((a, b) => a + b, 0);
  return [
    line ? h('p', {}, 'This example uses ' + line + '.') : null,
    h('p', {}, 'You pay ' + money(total) + ' in ' + (ex.outflows || []).length + ' payments.'),
    h('div', { class: 'table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Month by month cash flows' },
      h('table', {}, h('thead', {}, h('tr', {}, cols.map(c => h('th', { scope: 'col' }, nice(c))))),
        h('tbody', {}, rows.map(row => h('tr', {}, cols.map(c => h('td', {}, cell(c, row[c])))))))),
  ];
}

function openDetail(label, text, which) {
  const examples = state.result.example_flows || {};
  $('detail-title').textContent = nice(label) + ': ' + text;
  const body = $('detail-body');
  body.textContent = '';
  const flows = h('div');
  const names = { low: 'Lowest cost', mid: 'Middle', high: 'Highest cost' };
  const tabs = Object.keys(names).filter(k => examples[k]).map(k => h('button', { type: 'button', 'data-k': k, onclick: () => pick(k) }, names[k]));
  function pick(k) {
    for (const t of tabs) t.setAttribute('aria-pressed', String(t.dataset.k === k));
    flows.textContent = '';
    if (examples[k]) flows.append(...flowBlock(examples[k]).filter(Boolean));
  }
  body.append(h('h3', {}, 'Cash flows'),
    h('p', {}, 'Examples by total cost. A rate or break-even limit can come from a different combination.'),
    h('div', { class: 'choices', role: 'group', 'aria-label': 'Example combination' }, tabs), flows,
    h('h3', {}, 'Where the inputs come from'), sourceList());
  pick(examples[which] ? which : 'mid');
  $('detail').showModal();
}

/* ---- assumption ranges ---- */

const scaleOf = unit => unit === 'money' ? 1 : 100;

function renderAssumptionForm() {
  const form = $('assume-form');
  form.textContent = '';
  if (!state.assumptions || !state.offer) return;
  const list = (state.assumptions.markets || {})[market()] || {};
  for (const [term, e] of Object.entries(list)) {
    const current = state.overrides[term] || e;
    const unit = e.unit === 'money' ? (market() === 'US' ? '$' : '₹') : e.unit === 'fraction_of_price' ? '% of price' : '% a year';
    const input = (side) => h('label', {}, (side === 'low' ? 'Low' : 'High') + ' (' + unit + ')',
      h('input', {
        type: 'text', inputmode: 'decimal', id: 'a-' + term + '-' + side, name: term + '.' + side,
        oninput: e => clearFieldError(e.target),
        value: current[side] === null ? '' : String(round(current[side] * scaleOf(e.unit))),
        placeholder: e[side] === null ? 'price ÷ months' : null,
      }));
    form.append(h('fieldset', { class: 'range' }, h('legend', {}, LABELS[term] || term),
      h('div', { class: 'pair' }, input('low'), input('high')),
      h('p', {}, ...provenance(state.overrides[term] ? { status: 'edited by you' } : e).flat(), e.note || '')));
  }
  const counts = {};
  for (const [term, e] of Object.entries(list)) {
    const status = state.overrides[term] ? 'edited by you' : e.status || 'unverified';
    counts[status] = (counts[status] || 0) + 1;
  }
  $('assume-title').textContent = 'Assumed ranges, editable (' + Object.entries(counts).map(([k, n]) => n + ' ' + k).join(', ') + ')';
  form.append(h('div', { class: 'actions' }, h('button', { type: 'submit', id: 'assume-apply' }, 'Apply ranges'),
    h('button', { type: 'button', id: 'assume-reset', onclick: () => applyOverrides({}) }, 'Reset to defaults')),
    h('p', { id: 'assume-locked' }, 'Confirm the blanks first; ranges can be applied after that.'));
  lockAssumptions();
}

// ranges are applied only to blanks the user has confirmed
function lockAssumptions() {
  for (const b of $('assume-form').querySelectorAll('button')) b.disabled = !state.result;
  const note = $('assume-locked');
  if (note) note.hidden = !!state.result;
}

async function applyOverrides(next) {
  if (!state.result || state.busy) return false;
  const previous = state.overrides;
  const focused = $('assume-form').contains(document.activeElement) ? document.activeElement.id : 'assume-apply';
  state.overrides = next;
  state.baseline = null;
  state.scale = 0;
  const outcome = await calculate();
  if (outcome === 'superseded') return false;
  if (!outcome) {
    state.overrides = previous;
    return false;
  }
  renderAssumptionForm();
  $(focused).focus({ preventScroll: true });
  return true;
}

$('assume-form').addEventListener('submit', e => {
  e.preventDefault();
  const list = state.assumptions.markets[market()];
  const data = new FormData(e.target);
  const next = {};
  for (const [term, entry] of Object.entries(list)) {
    const [low, high] = ['low', 'high'].map(side => {
      const text = String(data.get(term + '.' + side)).trim();
      if (text === '') return entry[side] === null ? null : NaN;
      const bare = text.replace(/[,\s₹$%]/g, '');
      if (bare === '') return NaN;
      return Number(bare) / scaleOf(entry.unit);
    });
    if (!(Number.isFinite(low) && low >= 0 && (high === null || (Number.isFinite(high) && low <= high)))) {
      const control = e.target.elements[term + '.low'];
      fieldError(control, (LABELS[term] || term) + ': enter a low and a high, zero or more, with low not above high.', control.closest('fieldset'));
      showInvalid(control);
      return;
    }
    const tidy = v => v === null ? null : round(v);
    if (tidy(low) !== tidy(entry.low) || tidy(high) !== tidy(entry.high)) next[term] = { low: tidy(low), high: tidy(high) };
  }
  applyOverrides(next).then(ok => { if (ok) announce('Ranges applied. ' + spoken()); });
});

/* ---- wiring ---- */

$('ad').addEventListener('submit', e => { e.preventDefault(); if (state.busy) return; calculate('headline'); });
$('detail-close').addEventListener('click', () => $('detail').close());

async function pickSample(id) {
  try {
    loadOffer(await api('/api/samples/' + encodeURIComponent(id)));
    for (const b of $('samples').children) b.setAttribute('aria-pressed', String(b.dataset.id === id));
  } catch (e) { fail(e.message); }
}

$('own-text').addEventListener('input', () => {
  if ($('own-text').value) $('own-file').value = '';
});
$('own-file').addEventListener('change', () => {
  if ($('own-file').files.length) $('own-text').value = '';
});

$('own-form').addEventListener('submit', async e => {
  e.preventDefault();
  const file = $('own-file').files[0];
  const text = $('own-text').value.trim();
  const status = $('own-status');
  if (!file && !text) { status.textContent = 'Paste some text or choose a screenshot first.'; return; }
  if (file) {
    if (file.type && !['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      status.textContent = 'Only PNG, JPEG or WebP images are accepted.';
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      status.textContent = 'The file is larger than 5 MB.';
      return;
    }
  }
  const form = new FormData();
  if (file) form.append('file', file); else form.append('text', text);
  const button = e.target.querySelector('button');
  if (button.getAttribute('aria-disabled') === 'true') return;
  button.setAttribute('aria-disabled', 'true');
  status.textContent = 'Reading the offer…';
  try {
    const data = await api('/api/extract', { method: 'POST', body: form });
    if (state.offer && state.offer.imageUrl) URL.revokeObjectURL(state.offer.imageUrl);
    loadOffer(data, file ? URL.createObjectURL(file) : null);
    for (const b of $('samples').children) b.setAttribute('aria-pressed', 'false');
    status.textContent = data.notice || 'Done. Check the blanks in the offer above.';
    $('ad').scrollIntoView({ block: 'start' });
    $('f-price').focus({ preventScroll: true });
  } catch (err) {
    status.textContent = err.status === 503 && /GEMINI_API_KEY/.test(err.message)
      ? 'Reading a screenshot needs a model key (GEMINI_API_KEY) on the server. Paste the offer text instead, or use a sample offer.'
      : err.message;
  } finally {
    button.removeAttribute('aria-disabled');
  }
});

(async () => {
  try {
    state.assumptions = await api('/api/assumptions');
    renderAssumptionForm();
  } catch (e) { fail('Could not load the assumption ranges: ' + e.message); }
  try {
    const samples = await api('/api/samples');
    for (const sample of samples) {
      $('samples').append(h('button', { type: 'button', 'data-id': sample.id, 'aria-pressed': 'false', onclick: () => pickSample(sample.id) }, sample.title));
    }
    const first = samples.find(x => x.id === 'us-deferred') || samples.find(x => x.default) || samples[0];
    if (first) await pickSample(first.id);
  } catch (e) {
    fail('Could not load the sample offers: ' + e.message);
    $('ad-copy').textContent = 'No sample loaded.';
  }
})();
