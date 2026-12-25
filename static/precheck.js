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

async function api(url, options) {
  let res;
  try { res = await fetch(url, options); }
  catch { throw new Error('Could not reach the server.'); }
  const body = await res.json().catch(() => null);
  if (!res.ok || body === null) {
    const d = body && body.detail;
    throw Object.assign(new Error(typeof d === 'string' ? d : 'Request failed (' + res.status + ').'), { status: res.status });
  }
  return body;
}

function fail(message) {
  $('error').textContent = message || '';
  $('error').hidden = !message;
}

const texts = {};

const NAMES = {
  price: 'Price', months: 'Months', fee: 'Fee', bank_rate: 'Bank rate', apr: 'APR', interest_type: 'Interest type',
  monthly_payment: 'Monthly payment', cash_discount: 'Discount for paying now',
};
const RATES = ['apr', 'bank_rate'];
const percent = v => (Math.round(v * 10000) / 100) + '%';
const cash = (v, market) => {
  const digits = market !== 'IN' && Math.abs(v) < 100 && !Number.isInteger(v) ? 2 : 0;
  return (market === 'IN' ? '₹' : '$') +
    v.toLocaleString(market === 'IN' ? 'en-IN' : 'en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
};
const isLink = url => /^https?:\/\//i.test(url || '');

function provenance(a) {
  return ['Status: ' + (a.status || 'unverified') + '. ',
    isLink(a.source_url) ? h('span', {}, 'Source: ', h('a', { class: 'url', href: a.source_url, rel: 'noopener noreferrer' }, a.source_url), '. ') : 'No source link. '];
}

function shown(name, v, market) {
  if (typeof v !== 'number') return String(v);
  return RATES.includes(name) ? percent(v) : name === 'months' ? String(v) : cash(v, market);
}

function rangeText(a, market) {
  const f = v => a.unit === 'money' ? cash(v, market) : percent(v) + (a.unit === 'fraction_of_price' ? ' of price' : ' a year');
  return f(a.low) + ' to ' + (a.high === null ? 'the price divided by the months' : f(a.high));
}

function flowTable(ex, market) {
  const rows = ex.rows.map((row, i) => ({ ...row, outflow: ex.outflows[i] }));
  const cols = Object.keys(rows[0]);
  const nice = k => (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, ' ');
  return [
    h('p', {}, 'This example uses ' + Object.entries(ex.inputs).map(([k, v]) => (NAMES[k] || k) + ': ' + shown(k, v, market)).join('; ') + '.'),
    h('p', {}, 'Payments total ' + cash(ex.outflows.reduce((a, b) => a + b, 0), market) + '.'),
    h('div', { class: 'table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Month by month cash flows' },
      h('table', {}, h('thead', {}, h('tr', {}, cols.map(c => h('th', { scope: 'col' }, nice(c))))),
        h('tbody', {}, rows.map(row => h('tr', {}, cols.map(c => h('td', {}, c === 'month' ? String(row[c]) : cash(row[c], market)))))))),
  ];
}

function openDetail(item, amount, side, market) {
  const { detail } = item.effect;
  const flows = h('div');
  const tabs = [['low', 'Lowest'], ['high', 'Highest']].map(([k, t]) => h('button', { type: 'button', 'data-k': k, onclick: () => pick(k) }, t));
  function pick(k) {
    for (const t of tabs) t.setAttribute('aria-pressed', String(t.dataset.k === k));
    flows.textContent = '';
    flows.append(...flowTable(detail.examples[k], market));
  }
  const dialog = h('dialog', { 'aria-labelledby': 'detail-title', onclose: () => dialog.remove() },
    h('div', { class: 'dialog-head' }, h('h2', { id: 'detail-title' }, (item.label || item.term) + ': ' + amount),
      h('button', { type: 'button', onclick: () => dialog.close() }, 'Close')),
    h('h3', {}, 'Assumed range'),
    detail.assumptions.length ? h('ul', { class: 'sources' }, detail.assumptions.map(a => h('li', {},
      h('strong', {}, a.label + ': ' + rangeText(a, market)), '. Assumption. ', ...provenance(a),
      (a.date ? 'Entered ' + a.date + '. ' : '') + a.note)))
      : h('p', {}, 'No numeric range: each possible value is tried.'),
    h('h3', {}, 'Method'), h('p', {}, detail.method),
    h('h3', {}, 'Cash flows'), h('div', { class: 'choices', role: 'group', 'aria-label': 'Example' }, tabs), flows);
  document.body.append(dialog);
  pick(side);
  dialog.showModal();
}

function effectText(item, market) {
  const { text, detail } = item.effect;
  if (!detail) return text;
  let n = 0;
  return text.split(/([₹$][\d,]*\d)/).map((part, i) => {
    if (i % 2 === 0) return part;
    const side = n++ === 0 ? 'low' : 'high';
    const button = h('button', {
      type: 'button', class: 'num', 'aria-haspopup': 'dialog',
      'aria-label': part + ', ' + side + 'est effect. Show assumed range and cash flows',
      onclick: e => { e.currentTarget.focus({ preventScroll: true }); openDetail(item, part, side, market); },
    }, part);
    // the print stylesheet hides buttons; these carry the amounts
    button.style.setProperty('display', 'inline', 'important');
    return button;
  });
}

function render(report, adText) {
  const box = $('report');
  box.textContent = '';
  const missing = report.missing || [];
  box.append(...[
    h('h2', {}, 'Offer precheck: ' + (missing.length ? missing.length + (missing.length === 1 ? ' term' : ' terms') + ' to add or clarify' : 'no missing terms found')),
    h('p', {}, 'Market: ' + (report.market === 'IN' ? 'India' : report.market === 'US' ? 'United States' : report.market) + '. Run on ' + new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) + '. Not legal advice.'),
    // a corrected proof: the copy with its gaps on one side, the wording for each on the other
    h('div', { class: 'proof' + (missing.length ? '' : ' clean') },
      h('section', { class: 'proof-copy' }, h('h3', {}, 'Copy checked'),
        h('div', { class: 'proof-ad' },
          adText ? h('p', { class: 'proof-words' }, adText) : null,
          missing.length ? h('ul', { class: 'voids' }, missing.map((m, i) => h('li', {},
            h('span', { class: 'mark-n' }, String(i + 1)),
            h('span', { class: 'void' + (m.status === 'ambiguous' ? ' unclear' : '') }, (m.label || m.term) + (m.status === 'ambiguous' ? ': unclear' : ': not said')))))
            : h('p', { class: 'all-said' }, 'Nothing to add. Every term checked is stated.'))),
      missing.length ? h('section', { class: 'proof-notes' }, h('h3', {}, 'Corrections'), missing.map((m, i) => h('div', { class: 'term' },
        h('h4', {}, h('span', { class: 'mark-n' }, String(i + 1)), m.label || m.term, h('span', { class: 'status-tag' }, m.status)),
        m.suggested_wording ? [h('p', { class: 'vh' }, 'Suggested wording, fill the blanks with your real terms:'), h('blockquote', {}, m.suggested_wording)] : null,
        m.effect && m.effect.text ? h('p', {}, h('strong', {}, 'Why it matters: '), effectText(m, report.market)) : null,
        ((m.effect && m.effect.detail && m.effect.detail.assumptions) || []).map(a =>
          h('p', { class: 'range-source' }, 'Assumed range for ' + a.label + ': ' + rangeText(a, report.market) + '. ', ...provenance(a)))))) : null),
    (report.references || []).length ? h('section', {}, h('h3', {}, 'References'), report.references.map(r => h('div', {},
      h('p', {}, /^https?:\/\//i.test(r.url || '') ? h('a', { href: r.url, rel: 'noopener noreferrer' }, r.title) : h('strong', {}, r.title),
        [r.scope, r.paragraph && (r.paragraph.includes(',') ? 'Paragraphs ' : 'Paragraph ') + r.paragraph].filter(Boolean).map((x, i) => (i ? ' ' : '. ') + x)),
      r.quote ? h('blockquote', {}, r.quote) : null))) : null,
    h('p', { class: 'print-note' }, 'Cost effects use assumed ranges, not quotes; each range, its source and status are listed on the screen version and in data/assumptions.v1.json.'),
    h('p', { class: 'disclaimer' }, report.disclaimer || 'Not legal advice.'),
    h('button', { type: 'button', onclick: () => window.print() }, 'Print or save as PDF'),
  ].filter(Boolean));
  $('pre-empty').hidden = true;
  box.hidden = false;
  box.focus();
}

$('pre-sample').addEventListener('change', async e => {
  const id = e.target.value;
  if (!id) return;
  try {
    if (!(id in texts)) texts[id] = (await api('/api/samples/' + encodeURIComponent(id))).ad_text || '';
    $('pre-text').value = texts[id];
    fail('');
  } catch (err) { fail(err.message); }
});

$('pre-text').addEventListener('input', () => { $('pre-sample').value = ''; });

$('pre-form').addEventListener('submit', async e => {
  e.preventDefault();
  const button = e.target.querySelector('button');
  if (button.getAttribute('aria-disabled') === 'true') return;
  const id = $('pre-sample').value;
  const text = $('pre-text').value.trim();
  if (!id && !text) { fail('Paste your offer copy or pick a sample.'); $('pre-text').focus(); return; }
  fail('');
  $('report').hidden = true;
  $('status').textContent = 'Checking…';
  button.setAttribute('aria-disabled', 'true');
  try {
    const report = await api('/api/precheck', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(id ? { sample_id: id } : { text }),
    });
    $('status').textContent = report.notice || 'Report ready.';
    render(report, text);
  } catch (err) {
    $('status').textContent = '';
    fail(err.status === 503 && /GEMINI_API_KEY/.test(err.message) ? 'Checking your own copy needs a model key on the server (' + err.message + '). Samples work without one.' : err.message);
  } finally {
    button.removeAttribute('aria-disabled');
  }
});

api('/api/samples').then(list => {
  for (const s of list) $('pre-sample').append(h('option', { value: s.id }, s.title));
}).catch(err => fail('Could not load samples: ' + err.message));
