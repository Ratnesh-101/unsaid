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
  alt_choice: 'If you paid now, where would the money come from?',
  fee: 'How much is the processing fee?',
  bank_rate: 'What yearly interest rate does your bank charge on this EMI?',
  apr: 'What APR applies if the promotion ends with a balance left?',
  interest_type: 'If a balance is left at the end, is interest charged back to the start (deferred) or waived?',
  cash_discount: 'How much less would you pay if you paid in full now?',
  monthly_payment: 'How much will you pay each month?',
};
const CHOICES = {
  alt_choice: [['savings', 'Use savings'], ['borrow', 'Borrow it'], ['card', 'Carry a card balance']],
  interest_type: [['deferred', 'Deferred'], ['waived', 'Waived']],
};
const RATES = ['bank_rate', 'apr', 'alt_rate', 'alt_savings', 'alt_borrow', 'alt_card'];

const state = {
  offer: null, answers: {}, skipped: new Set(), overrides: {}, result: null,
  baseline: null, perUnit: 0, assumptions: null, seq: 0, sample: null, busy: false,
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
const spoken = () => {
  const r = state.result;
  const total = money(r.cost_min) === money(r.cost_max) ? money(r.cost_min) : money(r.cost_min) + ' to ' + money(r.cost_max);
  return verdictLabel(r) + '. Extra cost of the plan: ' + total + '. ' + $('headline-detail').textContent;
};
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const phase = name => { document.body.dataset.phase = name; };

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

/* ---- your own offer opens where the ad sits ---- */

function showOwn(open) {
  if (open) document.body.dataset.own = 'true';
  else delete document.body.dataset.own;
  document.querySelector('.own-link').setAttribute('aria-expanded', String(open));
}

function loadOffer(data, imageUrl) {
  showOwn(false);
  state.seq++;
  $('quick-notice').textContent = data.notice || '';
  $('quick-notice').hidden = !data.notice;
  state.offer = { market: data.market, fields: data.fields || {}, adText: data.ad_text, imageUrl, id: data.id };
  state.original = data;
  state.decidedBy = null;
  Object.assign(state, { answers: {}, skipped: new Set(), overrides: {}, result: null, baseline: null, perUnit: 0 });
  announce('');
  $('output').hidden = true;
  $('waiting').hidden = false;
  $('confirm').disabled = false;
  $('confirm').textContent = 'Print the real price tag';
  phase('offer');
  fail('');
  renderAd();
  renderSlots();
  renderAssumptionForm();
}

// the ad's own promise, in its own words; null when the text makes none
const CLAIM = /no[- ]cost emi|zero[- ]cost emi|0% (?:apr|interest|emi)|0%|no interest|interest[- ]free/i;

function claimText() {
  const found = (state.offer.adText || '').match(CLAIM);
  if (found) return found[0].charAt(0).toUpperCase() + found[0].slice(1);
  const price = state.offer.fields.price;
  return price && num(price.value) ? money(price.value) : 'An instalment offer';
}

// text with the phrases Unsaid read as terms wrapped, so a row can light up its source
function marked(text, named) {
  const spans = [];
  for (const [name, f] of Object.entries(state.offer.fields)) {
    const at = f && f.snippet ? text.indexOf(f.snippet) : -1;
    if (at >= 0) spans.push([at, at + f.snippet.length, name]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  const out = [];
  let pos = 0;
  for (const [a, b, name] of spans) {
    if (b <= pos) continue;
    const start = Math.max(a, pos);
    out.push(text.slice(pos, start), h('mark', { 'data-term': name, 'data-label': named ? SHORT[name] || LABELS[name] : null }, text.slice(start, b)));
    pos = b;
  }
  out.push(text.slice(pos));
  return out;
}

const SHORT = { price: 'price', months: 'months', fee: 'fee', bank_rate: 'bank rate', apr: 'APR', interest_type: 'interest', monthly_payment: 'per month', cash_discount: 'discount' };

function renderAd() {
  const { adText, imageUrl, id } = state.offer;
  const box = $('ad-copy');
  box.textContent = '';
  box.dataset.ad = id || 'own';
  $('claim-offer').textContent = claimText();
  if (adText === null || adText === undefined) {
    box.append(imageUrl ? h('img', { src: imageUrl, alt: 'Your uploaded offer screenshot' }) : 'Screenshot offer');
    return;
  }
  const lines = adText.split('\n');
  const product = (lines[2] || '').match(/^(.*?),?(?: at)? ([₹$][\d,]+)\.$/);
  const claim = (lines[3] || '').match(CLAIM);
  if (!ART[id] || !product || !claim || claim.index !== 0) {
    box.dataset.ad = 'own';
    box.append(h('p', { class: 'poster-brand' }, 'Your offer, as you pasted it'), h('p', { class: 'poster-text' }, marked(adText, true)),
      h('p', { class: 'poster-note own-key' }, 'Underlined words are what was read as a term. Anything without one is a blank.'));
    return;
  }
  const art = h('div', { class: 'poster-art' });
  art.innerHTML = ART[id];
  box.append(
    h('div', { class: 'poster-top' }, h('p', { class: 'poster-brand' }, lines[1]), h('p', { class: 'poster-note' }, 'Fictional ad, invented brand')),
    h('p', { class: 'poster-claim' }, marked(claim[0])),
    h('p', { class: 'poster-sub' }, marked(lines[3].slice(claim[0].length).trim())),
    art,
    h('div', { class: 'poster-foot' },
      h('p', { class: 'poster-product' }, h('span', {}, product[1]), h('b', {}, marked(product[2]))),
      h('p', { class: 'poster-small' }, marked(lines.slice(4).join(' ')))));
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
    control.addEventListener('focus', () => noteFor(name));
    control.addEventListener('blur', () => noteFor(null));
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
  noteFor(null);
}

// one line under the rows explains the row in use, and the ad shows where it was read
function noteFor(name) {
  for (const m of $('ad-copy').querySelectorAll('mark')) m.classList.toggle('lit', m.dataset.term === name);
  const src = name && $('f-' + name + '-src');
  $('slot-note').textContent = src ? src.textContent : 'A blank stays unknown. It never counts as zero.';
}

function describeSlot(name) {
  const field = state.offer.fields[name] || { status: 'missing' };
  const control = $('f-' + name);
  const slot = $('f-' + name + '-slot');
  const src = $('f-' + name + '-src');
  src.textContent = '';
  const quote = field.snippet ? [' The ad says “' + field.snippet + '”.'] : [];
  const value = fromInput(name, control.value);
  let status, tag, extra = [];
  if (name in state.answers) {
    status = 'answer'; tag = 'Your answer.';
  } else if (field.status === 'stated' && value === field.value) {
    status = 'stated'; tag = 'In the ad.'; extra = quote;
  } else if (value !== null) {
    status = 'edited'; tag = 'You entered this.';
    extra = quote;
  } else if (field.status === 'ambiguous') {
    status = 'ambiguous'; tag = 'Unclear.'; extra = [...quote];
    if (field.value !== null && field.value !== undefined) {
      extra.push(h('button', {
        type: 'button',
        onclick: () => { control.value = toInput(name, field.value); edited(name); control.focus(); },
      }, 'Use ' + show(name, field.value)));
    }
  } else if (field.status === 'stated') {
    status = 'missing'; tag = 'Blank.'; extra = [' You cleared this.', ...quote];
  } else {
    status = 'missing'; tag = 'Missing.'; extra = [' The ad does not say.'];
  }
  slot.dataset.state = status;
  src.append(h('b', {}, tag), ...extra);
  if (document.activeElement === control) noteFor(name);
  // yellow only while a term really is blank
  const blank = FIELDS[market()].some(n => $('f-' + n) && fromInput(n, $('f-' + n).value) === null);
  $('hole').className = blank ? 'hole' : 'stated';
  $('hole').textContent = blank ? 'not said' : 'not worked out yet';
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
  for (const b of [$('confirm'), ...document.querySelectorAll('#question button, #answered button, #assume-form button')]) {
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
  if (document.body.dataset.phase === 'offer' && document.startViewTransition && !calm()) {
    await document.startViewTransition(renderResult).updateCallbackDone;
  } else renderResult();
  if (focusTarget) {
    const el = $(focusTarget);
    el.focus({ preventScroll: true });
    if (focusTarget === 'headline') showVerdict(true);
  }
  return true;
}

function numButton(text, label, which) {
  return h('button', {
    type: 'button', class: 'num', 'aria-haspopup': 'dialog',
    'aria-label': text + ', ' + label + '. Show cash flows and source',
    onclick: e => { e.currentTarget.focus({ preventScroll: true }); openDetail(label, text, which); },
  }, priceParts(text));
}

// shop tickets set the currency sign small beside the figure
function priceParts(text) {
  const m = text.match(/^(-?)([₹$])(.+)$/);
  return m ? [m[1], h('span', { class: 'cur' }, m[2]), m[3]] : text;
}

function span(lo, hi, fmt, label) {
  if (fmt(lo) === fmt(hi)) return [numButton(fmt(lo), label, 'mid')];
  return [numButton(fmt(lo), 'lowest ' + label, 'low'), ' to ', numButton(fmt(hi), 'highest ' + label, 'high')];
}

// what was and was not counted, in words
function detailText(r) {
  const apr = num(r.apr_min) && num(r.apr_max)
    ? [' That is a nominal APR of ', ...span(r.apr_min, r.apr_max, percent, 'nominal APR'), '.'] : [];
  const open = (r.unknowns || []).length > 0 || Object.keys(r.assumptions_used || {}).length > 0;
  const free = money(r.cost_max) === money(0);
  const before = [free ? 'The plan adds no charges and loses no discount.'
    : 'The extra cost is charges plus the discount you give up, before counting what your money could earn.', ...(free ? [] : apr)];
  const label = verdictLabel(r);
  const after = r.verdict === 'cant_tell' ? 'either way could cost less.'
    : label.charAt(0).toLowerCase() + label.slice(1) + (open ? ' for every value tested in what is still open.' : ' when these terms apply.');
  return [...before, ' After counting what your money could earn, ' + after];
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
  box.append(h('div', { class: 'breakeven' }, h('h2', {}, 'The discount that would settle it'), h('p', {}, text)));
}

const LINES = [
  { key: 'fee_cost', id: 'fee', terms: ['fee'], label: () => market() === 'IN' ? 'Processing fee, with GST' : 'Card or plan fee' },
  { key: 'interest_cost', id: 'interest', terms: ['bank_rate', 'apr', 'monthly_payment', 'interest_type'],
    label: r => market() === 'US' ? 'Interest, if a balance is left' : num(r.implied_rate) ? 'Interest, with GST' : 'GST on the bank’s interest' },
  { key: 'discount', id: 'discount', terms: ['cash_discount'], label: () => 'Discount you give up' },
];

const wide = (r, key) => money(r[key + '_min']) === money(r[key + '_max']) ? 0 : r[key + '_max'] - r[key + '_min'];

// a printed amount: one price when known, two prices with a yellow gap between them when not
function amount(r, key, label, preview) {
  const lo = r[key + '_min'], hi = r[key + '_max'];
  const figure = preview ? v => h('span', { class: 'num plain' }, priceParts(money(v))) : (v, l, which) => numButton(money(v), l, which);
  if (!wide(r, key)) return [figure(lo, label, 'mid')];
  return [figure(lo, 'lowest ' + label, 'low'), h('span', { class: 'vh' }, ' to '),
    h('span', { class: 'gap', 'data-key': key, 'aria-hidden': 'true' }), figure(hi, 'highest ' + label, 'high')];
}

function lineStatus(line, r) {
  const open = (r.unknowns || []).map(termOf);
  if (line.terms.some(t => open.includes(t))) return 'Not in the ad';
  if (line.terms.some(t => t in state.answers)) return 'Your answer';
  const typed = line.terms.some(t => num(state.used.terms[t]) && (state.offer.fields[t] || {}).value !== state.used.terms[t]);
  return typed ? 'You entered' : 'In the ad';
}

function renderBars(r) {
  const asked = (nextQuestion(r) || {}).term;
  $('bars').replaceChildren(...LINES.map(line => {
    const status = lineStatus(line, r), label = line.label(r);
    return h('div', { class: 'line', id: 'bar-' + line.id, 'data-asked': line.terms.includes(asked), 'data-status': status },
      h('p', { class: 'line-label' }, label, h('span', { class: 'line-status' }, status)),
      h('p', { class: 'line-amount' }, amount(r, line.key, label.toLowerCase())));
  }));
}

function renderHeadline(r) {
  const settled = r.verdict !== 'cant_tell';
  const open = (r.unknowns || []).length > 0 || Object.keys(r.assumptions_used || {}).length > 0;
  $('ticket').dataset.verdict = r.verdict;
  $('headline').replaceChildren(
    h('p', { class: 'verdict' + (verdictLabel(r).length > 24 ? ' long' : '') }, h('strong', {}, verdictLabel(r)),
      h('span', {}, settled ? (open ? 'in every case tested' : 'when these terms apply') : 'Either way could cost less')),
    h('div', { class: 'versus' },
      h('p', { class: 'versus-k' }, 'The ad says'),
      h('p', { class: 'versus-v' }, claimText()),
      h('p', { class: 'versus-k' }, wide(r, 'cost') ? 'It could add' : 'It adds'),
      h('p', { class: 'versus-v total', id: 'bar-cost' }, amount(r, 'cost', 'extra cost of the plan'))),
    h('p', { class: 'versus-note' }, 'on top of paying ' + money(state.used.price) + ' now, over ' + state.used.months + ' months'));
}

// every gap is drawn to one scale, fixed by the first tag printed for this offer
function drawGaps(before, r = state.result) {
  const row = $('bar-cost');
  if (r === state.result && (!state.baseline || wide(r, 'cost') > wide(state.baseline, 'cost'))) { state.baseline = r; state.perUnit = 0; }
  const all = [...document.querySelectorAll('#ticket .gap')];
  const from = new Map(all.map(g => [g, before ? wide(before, g.dataset.key) : 0]));
  for (const g of all) g.style.width = '0px';
  row.style.fontSize = '';
  const used = () => [...row.querySelectorAll('.num')].reduce((a, b) => a + b.getBoundingClientRect().width, 0);
  const cost = wide(r, 'cost');
  const need = () => used() + 16 + (state.perUnit ? cost * state.perUnit : cost ? row.clientWidth * .24 : 0);
  let size = parseFloat(getComputedStyle(row).fontSize);
  while (size > 18 && need() > row.clientWidth) { size -= 1; row.style.fontSize = size + 'px'; }
  if (!state.perUnit && cost) state.perUnit = Math.max(24, row.clientWidth - used() - 16) / cost;
  for (const g of all) {
    const px = v => Math.max(4, v * state.perUnit) + 'px';
    const to = px(wide(r, g.dataset.key));
    g.style.width = to;
    if (before && !calm() && g.animate) g.animate([{ width: px(from.get(g)) }, { width: to }], { duration: 320, easing: 'cubic-bezier(.3,0,.1,1)' });
  }
}

const termOf = u => typeof u === 'string' ? u : u.term;

/* ---- the tag follows the slider; nothing is kept until "Answer" ---- */

// the slider's ends are the ends of the assumed range, which the calculation already tries
function sliderRange(term, r) {
  if (r.question && r.question.term === term) return [r.question.options[0], r.question.options[r.question.options.length - 1]];
  const base = state.assumptions && state.assumptions.markets[market()][term];
  if (!base) return null;
  const entry = state.overrides[term] || base;
  const unit = base.unit === 'fraction_of_price' ? state.used.price : 1;
  const clears = state.used.price / state.used.months;
  const high = entry.high === null || entry.high === undefined ? clears : entry.high * unit;
  const low = term === 'monthly_payment' ? Math.min(entry.low * unit, clears / 2) : entry.low * unit;
  return [low, high];
}

function niceStep(width) {
  const raw = width / 60, ten = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].find(k => k * ten >= raw) * ten;
}

let previewTimer = 0, previewAbort = null, previewKey = '', previewSpoken = 0;

function preview(term, value) {
  clearTimeout(previewTimer);
  const key = previewKey = term + '=' + value, seq = state.seq;
  previewTimer = setTimeout(async () => {
    if (previewAbort) previewAbort.abort();
    previewAbort = new AbortController();
    let r;
    try {
      r = await api('/api/evaluate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: previewAbort.signal,
        body: JSON.stringify({ ...state.used, known: { ...state.answers, [term]: value }, overrides: state.overrides }),
      });
    } catch (e) {
      if (key === previewKey && e.status) dropPreview();
      return;
    }
    if (key !== previewKey || seq !== state.seq) return;
    paintPreview(r, term, value);
    clearTimeout(previewSpoken);
    previewSpoken = setTimeout(() => announce('Preview. Extra cost ' + range(r) + '. Press Answer to keep it.'), 700);
  }, 60);
}

const range = r => wide(r, 'cost') ? money(r.cost_min) + ' to ' + money(r.cost_max) : money(r.cost_min);

function paintPreview(r, term, value) {
  $('ticket').dataset.preview = 'true';
  $('bar-cost').replaceChildren(...amount(r, 'cost', 'extra cost', true));
  $('bar-cost').previousElementSibling.textContent = wide(r, 'cost') ? 'It could add' : 'It adds';
  document.querySelector('.versus-note').replaceChildren(
    h('strong', {}, 'Preview at ' + show(term, value) + '.'), ' Press Answer to keep it.');
  for (const line of LINES) {
    const cell = document.querySelector('#bar-' + line.id + ' .line-amount');
    if (cell) cell.replaceChildren(...amount(r, line.key, line.label(r).toLowerCase(), true));
  }
  renderSplit(r);
  drawGaps(null, r);
}

function dropPreview() {
  clearTimeout(previewTimer);
  clearTimeout(previewSpoken);
  previewKey = '';
  if (!$('ticket').dataset.preview) return;
  delete $('ticket').dataset.preview;
  renderHeadline(state.result);
  renderBars(state.result);
  renderSplit(state.result);
  drawGaps();
}

function nextQuestion(r) {
  if (r.question && !state.skipped.has(r.question.term)) return { term: r.question.term, best: true };
  if (!r.question && r.verdict !== 'cant_tell') return null;
  const term = (r.unknowns || []).map(termOf).find(t => !state.skipped.has(t) && QUESTIONS[t]);
  return term ? { term, best: false } : null;
}

function why(q, when) {
  if (q.reduction > 1e-9) return when + ' because it is the most likely to change the answer.';
  if (q.width_reduction >= 0.005) return when + ' because it would narrow the cost.';
  return when + '. It is still blank.';
}

/* ---- once the verdict is settled it becomes the main thing beside the tag ---- */

// one sentence on why, from figures already on the tag
function reason(r) {
  const months = state.used.months + (state.used.months === 1 ? ' month' : ' months');
  const earns = { savings: 'your savings would earn', borrow: 'avoiding that loan would save', card: 'avoiding that card interest would save' }[state.answers.alt_choice]
    || 'keeping your money would be worth';
  if (r.verdict === 'pay_now') return 'The plan adds at least ' + money(r.cost_min) + ', more than ' + earns + ' over ' + months + '.';
  if (r.verdict === 'plan' && r.cost_max <= 0.005) return 'The plan adds no charges and you give up no discount, so paying later costs you nothing extra.';
  if (r.verdict === 'plan') return 'The plan adds at most ' + money(r.cost_max) + ', and what ' + earns.replace(' would be worth', ' is worth') + ' over ' + months + ' covers it.';
  return 'Both ways come to the same cost in every case tested.';
}

function renderDecided(r) {
  const box = $('decided');
  box.textContent = '';
  box.hidden = r.verdict === 'cant_tell';
  if (box.hidden) return;
  const by = state.decidedBy in state.answers ? state.decidedBy : null;
  box.append(...[
    h('h2', { id: 'd-title', tabindex: '-1' }, reason(r)),
    by ? h('p', { class: 'why' }, 'Your answer settled it: ' + (by === 'alt_choice'
      ? { savings: 'the money would come from savings', borrow: 'you would borrow the money', card: 'you would carry a card balance' }[state.answers[by]]
      : LABELS[by].toLowerCase() + ' of ' + show(by, state.answers[by])) + '.')
      : Object.keys(state.answers).length ? null : h('p', { class: 'why' }, 'Settled before you answered anything, across the assumed ranges.'),
    h('div', { class: 'decided-actions' },
      h('button', { type: 'button', class: 'primary', onclick: startAgain }, 'Start again'),
      h('button', { type: 'button', onclick: () => window.print() }, 'Print this tag'))].filter(Boolean));
}

function startAgain() {
  loadOffer(state.original, state.offer.imageUrl);
  window.scrollTo(0, 0);
  $('confirm').focus({ preventScroll: true });
}

// where focus goes after the tag changes
// the panel when it is new, otherwise the next question
const focusResult = () => {
  const next = $('question').querySelector('input, .choices');
  ($('decided').hidden || (state.decidedSeen && next) ? $('q-title') : $('d-title')).focus({ preventScroll: true });
};

function renderQuestion(r) {
  dropPreview();
  renderDecided(r);
  $('question').hidden = false;
  $('question').classList.toggle('minor', r.verdict !== 'cant_tell');
  const box = $('question');
  box.textContent = '';
  const q = nextQuestion(r);
  const skipped = [...state.skipped];
  if (!q) {
    if (r.verdict !== 'cant_tell' && !skipped.length) { $('question').hidden = true; return; }
    let text;
    const unused = FIELDS[market()].filter(n => state.used.terms[n] === null && !(n in state.answers)).map(n => LABELS[n]);
    const filled = unused.length ? 'Still blank, but not used in this calculation: ' + unused.join(', ') + '.' : 'Every blank is filled.';
    if (skipped.length) text = 'No more questions. The range stays as wide as what you don’t know: ' + skipped.map(t => LABELS[t] || t).join(', ') + '.';
    else if (r.verdict === 'cant_tell' && !(r.unknowns || []).length) text = filled + ' The rate on your money is still a range, and the answer changes within it. Set low and high to your own rate under Assumed ranges below.';
    else if ((r.unknowns || []).length) text = 'No question left that would change the picture much.';
    else text = filled;
    box.append(h('h2', { id: 'q-title', tabindex: '-1' }, r.verdict === 'cant_tell' ? 'Can’t tell yet' : 'No more questions'), h('p', {}, text));
    if (skipped.length) box.append(h('button', {
      type: 'button', onclick: () => { state.skipped.clear(); renderQuestion(r); renderBars(r); drawGaps(); $('q-title').focus(); },
    }, 'Ask me those again'));
    return;
  }
  const { term } = q;
  const open = (r.unknowns || []).length;
  box.append(h('h2', { id: 'q-title', tabindex: '-1' }, QUESTIONS[term] || LABELS[term] || term),
    h('p', { class: 'why' }, why(q.best ? r.question : {}, Object.keys(state.answers).length || state.skipped.size ? 'Asked next' : 'Asked first'),
      ' ' + open + (open === 1 ? ' blank' : ' blanks') + ' still open.'));
  const idk = h('button', {
    type: 'button', class: 'idk',
    onclick: () => { state.skipped.add(term); renderQuestion(r); renderBars(r); drawGaps(); $('q-title').focus(); announce('Skipped. ' + $('q-title').textContent); },
  }, 'I don’t know');
  if (CHOICES[term]) {
    box.append(h('div', { class: 'choices', role: 'group', 'aria-labelledby': 'q-title' },
      CHOICES[term].map(([v, t]) => h('button', { type: 'button', onclick: () => answer(term, v) }, t)), idk));
    return;
  }
  const rate = RATES.includes(term);
  const bounds = sliderRange(term, r);
  let slider = null;
  const input = h('input', { id: 'q-input', type: 'text', inputmode: 'decimal', autocomplete: 'off',
    oninput: () => {
      clearFieldError(input);
      const v = fromInput(term, input.value.trim());
      if (v === null || Number.isNaN(v)) { markSlider(null); dropPreview(); return; }
      markSlider(v);
      preview(term, v);
    },
  });
  const markSlider = v => {
    if (!slider) return;
    slider.classList.toggle('unset', v === null);
    if (v !== null) slider.value = v;
    slider.setAttribute('aria-valuetext', v === null ? 'not set' : show(term, v));
  };
  if (bounds && bounds[1] > bounds[0]) {
    const [lo, hi] = bounds, step = rate ? niceStep((hi - lo) * 100) / 100 : niceStep(hi - lo);
    const take = raw => {
      const v = Math.min(hi, Math.max(lo, rate ? Math.round(raw * 10000) / 10000 : Math.round(raw * 100) / 100));
      input.value = toInput(term, v);
      clearFieldError(input);
      markSlider(v);
      preview(term, v);
    };
    const snap = raw => raw <= lo + step / 2 ? lo : raw >= hi - step / 2 ? hi : Math.round(raw / step) * step;
    slider = h('input', { id: 'q-slider', type: 'range', class: 'unset', min: lo, max: hi, step: 'any', value: (lo + hi) / 2,
      'aria-label': LABELS[term] + ', slider over the assumed range', 'aria-valuetext': 'not set',
      oninput: () => take(snap(Number(slider.value))),
      // a first tap on the thumb is a choice too, even if it does not move
      onpointerup: () => { if (slider.classList.contains('unset')) take(snap(Number(slider.value))); },
      onkeydown: e => {
        const by = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -10, PageUp: 10 }[e.key];
        if (!by && e.key !== 'Home' && e.key !== 'End') return;
        e.preventDefault();
        take(e.key === 'Home' ? lo : e.key === 'End' ? hi : Number(slider.value) + by * step);
      },
    });
  }
  box.append(h('form', {
    class: 'answer-row', novalidate: true,
    onsubmit: e => {
      e.preventDefault();
      const v = fromInput(term, input.value.trim());
      if (v === null || Number.isNaN(v)) { fieldError(input, 'Enter a number of zero or more, or choose “I don’t know”.', e.target); showInvalid(input); return; }
      answer(term, v);
    },
  }, h('label', { for: 'q-input' }, rate ? 'Percent a year' : 'Amount in ' + (market() === 'US' ? 'dollars' : 'rupees')),
    h('span', { class: 'field' }, rate ? null : h('span', { 'aria-hidden': 'true' }, market() === 'US' ? '$' : '₹'), input,
      rate ? h('span', { 'aria-hidden': 'true' }, '%') : null),
    h('button', { type: 'submit' }, 'Answer'), idk,
    slider ? h('div', { class: 'slide' }, slider, h('p', { 'aria-hidden': 'true' },
      h('span', {}, show(term, bounds[0])), h('span', {}, 'assumed range'), h('span', {}, show(term, bounds[1])))) : null));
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
  const range = r => wide(r, 'cost') ? money(r.cost_min) + ' to ' + money(r.cost_max) : money(r.cost_min);
  const a = wide(was, 'cost'), b = wide(now, 'cost');
  const note = costSame ? (was.verdict !== now.verdict ? 'Same cost, but your answer settles which way is cheaper.'
    : 'Your answer left the cost unchanged. It affects which way is cheaper.')
    : b < a - 0.005 ? 'Your answer closed ' + money(a - b) + ' of the gap.' : 'Your answer moved the cost.';
  $('change').append(h('p', {}, h('strong', {}, note), costSame ? '' : ' It was ' + range(was) + '.'));
  announce(note + ' ' + spoken());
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
  const n = x => x.toLocaleString('en-US');
  const part = (kind, count, label) => count ? h('span', { class: 'split-part ' + kind, style: 'flex-grow:' + count }) : null;
  box.append(
    h('div', { class: 'split-ends' },
      h('p', {}, 'Paying now cheaper ', h('strong', {}, n(c.now))),
      h('p', {}, 'Plan cheaper ', h('strong', {}, n(c.plan)))),
    h('div', { class: 'split-bar', 'aria-hidden': 'true' }, part('now', c.now), part('tie', c.tie), part('plan', c.plan)),
    h('p', { class: 'split-note' }, 'Out of ' + n(c.n) + ' assumed cases, not a probability.' + (c.tie ? ' ' + n(c.tie) + ' came out the same.' : '') +
      (before && before.n_scenarios > 1 ? ' Before this answer: ' + n(sides(before).now) + ' to ' + n(sides(before).plan) + '.' : '')));
}

// after an answer on a phone: the changed total and the next step, both on screen
function showOnPhone() {
  const top = id => $(id).getBoundingClientRect().top + window.scrollY;
  const bottom = id => $(id).getBoundingClientRect().bottom + window.scrollY;
  // a newly settled verdict shows its reason; otherwise the next question
  const next = !$('decided').hidden && document.activeElement === $('d-title') ? 'decided' : $('question').hidden ? 'decided' : 'question';
  const needed = bottom(next) - window.innerHeight + 8;
  window.scrollTo(0, Math.min(top('bar-cost') - 36, Math.max(top('ticket') - 6, needed)));
}

// keep the verdict, the cost and the next question on screen together
function showVerdict(arrive) {
  if (!arrive && window.innerWidth < 760) { showOnPhone(); return; }
  const tag = $('ticket').getBoundingClientRect(), q = $('question').getBoundingClientRect();
  if (!arrive && tag.top >= 0 && q.bottom <= window.innerHeight) return;
  if (tag.top + window.scrollY < 170 && q.bottom + window.scrollY <= window.innerHeight) window.scrollTo(0, 0);
  else $('ticket').scrollIntoView({ block: 'start' });
}

async function answer(term, value) {
  if (state.busy) return;
  clearTimeout(previewTimer);
  clearTimeout(previewSpoken);
  previewKey = '';
  const before = state.result;
  state.answers[term] = value;
  const control = $('f-' + term);
  if (control) control.value = toInput(term, value);
  const outcome = await calculate();
  if (outcome === 'superseded') return;
  if (!outcome) {
    delete state.answers[term];
    if (control) control.value = '';
    dropPreview();
    return;
  }
  if (control) describeSlot(term);
  state.decidedSeen = before.verdict !== 'cant_tell';
  if (before.verdict === 'cant_tell' && state.result.verdict !== 'cant_tell') state.decidedBy = term;
  renderDecided(state.result);
  // a verdict already read gives way to the question being answered, on narrow screens
  $('decided').classList.toggle('read', state.decidedSeen && !$('question').hidden);
  focusResult();
  drawGaps(before);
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
          const before = state.result;
          const outcome = await calculate();
          if (outcome === true) {
            drawGaps(before);
            if (state.result.verdict === 'cant_tell') state.decidedBy = null;
            state.decidedSeen = false;
            focusResult();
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
  previewKey = '';
  delete $('ticket').dataset.preview;
  phase('result');
  $('confirm').textContent = 'Print the tag again';
  renderHeadline(r);
  $('headline-detail').replaceChildren(...detailText(r));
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
  drawGaps();
  renderCases();
  lockAssumptions();
  const share = $('share');
  share.textContent = '';
  if (num(r.share_pay_now) && r.n_scenarios > 1) {
    share.append('Paying now came out cheaper in ', numButton(Math.round(r.share_pay_now * 100) + '%', 'share of combinations where paying now is cheaper', 'mid'),
      ' of ' + r.n_scenarios + ' combinations tested. ' + (r.weighting || ''));
  }
  announce(spoken());
}

/* ---- every tested case, asked for only while the section is open ---- */

let casesSeq = 0;

function renderCases() {
  const r = state.result, box = $('allcases');
  box.hidden = !r || r.n_scenarios < 2;
  if (box.hidden) return;
  $('cases-title').textContent = 'See all ' + r.n_scenarios.toLocaleString('en-US') + ' cases';
  if (box.open) loadCases();
}

async function loadCases() {
  const seq = ++casesSeq, stamp = state.seq;
  $('cases-summary').textContent = 'Drawing the cases…';
  let r;
  try {
    r = await api('/api/evaluate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...state.used, known: state.answers, overrides: state.overrides, cases: true }),
    });
  } catch (e) {
    if (seq === casesSeq) $('cases-summary').textContent = e.message;
    return;
  }
  if (seq === casesSeq && stamp === state.seq) drawCases(r.cases);
}

// one square per case, stacked by how much is at stake: left of the line the plan is cheaper, right of it paying now is
function drawCases(cases) {
  const n = cases.length, now = cases.filter(a => a > 0).length, plan = cases.filter(a => a < 0).length, tie = n - now - plan;
  const low = Math.min(0, ...cases), high = Math.max(0, ...cases);
  const canvas = $('field'), width = canvas.clientWidth, height = 220, span = high - low || 1;
  const stacks = size => {
    const columns = Math.max(1, Math.floor(width / size)), zero = Math.min(columns - 1, Math.round(-low / span * (columns - 1)));
    const at = a => a === 0 ? zero : a > 0 ? Math.min(columns - 1, zero + 1 + Math.floor(a / (high || 1) * (columns - zero - 2)))
      : Math.max(0, zero - 1 - Math.floor(a / (low || -1) * (zero - 1)));
    const heap = Array.from({ length: columns }, () => [0, 0]);
    for (const a of cases) heap[at(a)][a > 0 ? 1 : 0]++;
    return { heap, zero, tallest: Math.max(...heap.map(h => h[0] + h[1])) };
  };
  let size = 12, got = stacks(size);
  while (size > 6 && got.tallest * size > height) got = stacks(--size);
  // too many cases for one square each: draw solid bars whose height is the number of cases
  const bars = got.tallest * size > height;
  if (bars) got = stacks(size = 8);
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const g = canvas.getContext('2d');
  g.scale(ratio, ratio);
  g.clearRect(0, 0, width, height);
  got.heap.forEach(([other, paying], i) => {
    const count = other + paying, x = i * size + .5, side = size - 1.5;
    if (!count) return;
    // solid: paying now is cheaper; outlined: the plan is, or no difference
    const box = (y, tall) => {
      g.fillStyle = paying ? '#000' : '#fff';
      g.fillRect(x, y, side, tall);
      if (!paying) { g.lineWidth = 1.5; g.strokeStyle = '#000'; g.strokeRect(x + .5, y + .5, side - 1, Math.max(1, tall - 1)); }
    };
    if (bars) { const tall = Math.max(2, count / got.tallest * (height - 4)); box(height - tall, tall); }
    else for (let k = 0; k < count; k++) box(height - (k + 1) * size + .5, side);
  });
  g.fillStyle = '#000';
  g.fillRect((got.zero + .5) * size - 1, 0, 2, height);
  const many = v => v.toLocaleString('en-US') + (v === 1 ? ' case' : ' cases');
  $('cases-left').textContent = '← Plan cheaper: ' + plan.toLocaleString('en-US');
  $('cases-right').textContent = 'Paying now cheaper: ' + now.toLocaleString('en-US') + ' →';
  $('cases-min').textContent = low < 0 ? 'plan saves ' + money(-low) : '';
  $('cases-max').textContent = high > 0 ? 'paying now saves ' + money(high) : '';
  $('cases-summary').textContent = 'Of ' + many(n) + ', paying now is cheaper in ' + now.toLocaleString('en-US') + ' and the plan in ' + plan.toLocaleString('en-US')
    + (tie ? '; ' + tie.toLocaleString('en-US') + ' show no difference' : '') + '.';
  $('cases-note').textContent = (bars ? 'A taller bar means more cases. ' : 'Each square is one case. ')
    + 'The line is where the two cost the same; further from it means more money at stake. A case is one way the blanks could turn out, weighted equally, not a probability.';
}

$('allcases').addEventListener('toggle', () => { if ($('allcases').open && state.result) loadCases(); });
addEventListener('resize', () => { if ($('allcases').open && state.result && !$('output').hidden) loadCases(); });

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

$('more').open = innerWidth >= 760;

let drawn = innerWidth;
addEventListener('resize', () => {
  if (innerWidth === drawn || !state.result) return;
  drawn = innerWidth;
  state.baseline = null;
  drawGaps();
});

$('ad').addEventListener('submit', e => { e.preventDefault(); if (state.busy) return; calculate('headline'); });
$('detail-close').addEventListener('click', () => $('detail').close());

const ticketTitle = title => {
  const [name, ...rest] = title.split(': ');
  return rest.length ? [h('b', {}, name), h('span', { class: 'vh' }, ':'), ' ', h('span', {}, rest.join(': '))] : [title];
};

let picked = 0;

async function pickSample(id) {
  const mine = ++picked;
  try {
    const data = await api('/api/samples/' + encodeURIComponent(id));
    if (mine !== picked) return;
    loadOffer(data);
    for (const b of $('samples').children) {
      b.setAttribute('aria-pressed', String(b.dataset.id === id));
      if (b.dataset.id === id) document.querySelector('.rail').scrollLeft = b.offsetLeft - 16;
    }
  } catch (e) { fail(e.message); }
}

$('own-text').addEventListener('input', () => {
  if ($('own-text').value) $('own-file').value = '';
});
$('own-file').addEventListener('change', () => {
  if ($('own-file').files.length) $('own-text').value = '';
});

document.querySelector('.own-link').addEventListener('click', e => {
  e.preventDefault();
  showOwn(true);
  for (const b of $('samples').children) b.setAttribute('aria-pressed', 'false');
  window.scrollTo(0, 0);
  $('own-text').focus({ preventScroll: true });
});
$('own-close').addEventListener('click', () => {
  showOwn(false);
  for (const b of $('samples').children) b.setAttribute('aria-pressed', String(b.dataset.id === (state.offer || {}).id));
  document.querySelector('.own-link').focus();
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
    status.textContent = '';
    announce(data.notice || 'Done. Check the blanks in your offer.');
    window.scrollTo(0, 0);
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
      $('samples').append(h('button', { type: 'button', 'data-id': sample.id, 'aria-pressed': 'false', onclick: () => pickSample(sample.id) }, ...ticketTitle(sample.title)));
    }
    const first = samples.find(x => x.default) || samples[0];
    if (first) await pickSample(first.id);
  } catch (e) {
    fail('Could not load the sample offers: ' + e.message);
    $('ad-copy').textContent = 'No sample loaded.';
  }
})();
