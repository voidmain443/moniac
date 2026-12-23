/* moniac studio · the side panel: the chosen variable with its chart, equation, causes
   and loops, and the selection and loop highlight that the panel and the diagram share. */
import { chart } from './chart.js';
import { esc, fmt } from './format.js';
import { $, $$, BASE, CUR, S, paramLabel, ui } from './page.js';
import { drawTime, setTime } from './player.js';

// ---------------------------------------------------------------- selection and loops
export function select(name, quiet) {
  if (name && !S.st.elements[name]) name = null;
  S.sel = name;
  if (S.svg) {
    for (const n of $$('g.node', S.svg)) n.classList.toggle('sel', n.dataset.var === name);
    for (const l of $$('g.link', S.svg)) {
      l.classList.toggle('cause', !!name && l.dataset.dst === name);
      l.classList.toggle('effect', !!name && l.dataset.src === name);
    }
    for (const p of $$('g.pipe', S.svg)) p.classList.toggle('sel', p.dataset.var === name);
  }
  if (!quiet) {
    drawPanel();
    drawTime();
  }
}

function loopSets(id) {
  const lp = S.st.loops.find((l) => l.id === id);
  if (!lp) return null;
  const vs = lp.variables;
  const edges = new Set();
  for (let i = 0; i < vs.length; i++) edges.add(vs[i] + '\u0001' + vs[(i + 1) % vs.length]);
  return { vars: new Set(vs), edges };
}

export function showLoop(id) {
  if (!S.svg) return;
  const ls = id ? loopSets(id) : null;
  S.loop = ls ? id : null;
  S.svg.classList.toggle('dimmed', !!ls);
  for (const n of $$('g.node', S.svg)) n.classList.toggle('hi', !!ls && ls.vars.has(n.dataset.var));
  for (const l of $$('g.link', S.svg))
    l.classList.toggle('hi', !!ls && ls.edges.has(l.dataset.src + '\u0001' + l.dataset.dst));
  for (const p of $$('g.pipe', S.svg)) {
    const f = p.dataset.var;
    const fl = S.st.flows[f] || {};
    const on =
      !!ls &&
      ls.vars.has(f) &&
      ((fl.target && ls.edges.has(f + '\u0001' + fl.target)) || (fl.source && ls.edges.has(f + '\u0001' + fl.source)));
    p.classList.toggle('hi', on);
  }
  for (const m of $$('g.loopmark', S.svg)) m.classList.toggle('hi', m.dataset.loop === id);
  for (const b of $$('.loop-item')) b.classList.toggle('on', b.dataset.loop === id);
}

export function toggleLoop(id) {
  S.stickyLoop = S.stickyLoop === id ? null : id;
  showLoop(S.stickyLoop);
}

// ---------------------------------------------------------------- side panel
function seriesFor(name) {
  const out = [];
  const b = S.st.baseline.v[name];
  if (b) out.push({ label: ui('default_run'), color: BASE, values: b, width: 1.7 });
  for (const p of S.pins) if (p.run.v[name]) out.push({ label: paramLabel(p.params), color: p.color, values: p.run.v[name], width: 1.7 });
  if (S.run.v[name]) out.push({ label: ui('current_run'), color: CUR, values: S.run.v[name], width: 2.3 });
  return out;
}

function legendHTML(series) {
  if (series.length < 2) return '';
  return (
    '<div class="legend">' +
    series
      .slice()
      .reverse()
      .map((s) => `<span><i style="background:${s.color}"></i>${esc(s.label)}</span>`)
      .join('') +
    '</div>'
  );
}

function eqHTML(text) {
  const re = /[A-Za-z_ㄱ-힝][\wㄱ-힝]*/g;
  let out = '';
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    out += esc(text.slice(last, m.index));
    const w = m[0];
    const el = S.st.elements[w];
    out += el ? `<a href="#" data-var="${esc(w)}" title="${esc(el.label)}">${esc(w)}</a>` : esc(w);
    last = re.lastIndex;
  }
  return out + esc(text.slice(last));
}

function miniHTML(name, pol) {
  const el = S.st.elements[name];
  if (!el) return '';
  const sign = pol === '+' ? '+' : pol === '-' ? '−' : pol === '±' ? '±' : '';
  if (el.kind === 'const' || !S.run.v[name]) {
    const c = S.st.constants[name];
    const v = c ? S.params[name] : null;
    const changed = c && v !== c.value;
    return `<button type="button" class="mini${changed ? ' changed' : ''}" data-var="${esc(name)}"><span class="top-row"><span class="pol">${sign}</span><span class="lab">${esc(
      el.label,
    )}</span><span class="v">${c ? fmt(v) : esc(el.kind === 'lookup' ? ui('kind_lookup') : el.equation)}</span></span></button>`;
  }
  return `<button type="button" class="mini" data-var="${esc(name)}"><span class="top-row"><span class="pol">${sign}</span><span class="lab">${esc(
    el.label,
  )}</span><span class="v" data-now="${esc(name)}"></span></span><span class="chart" data-mini="${esc(name)}"></span></button>`;
}

function drawMinis(root) {
  for (const el of $$('[data-mini]', root)) {
    const name = el.dataset.mini;
    const series = [];
    if (S.st.baseline.v[name]) series.push({ label: ui('default_run'), color: BASE, values: S.st.baseline.v[name], width: 1.4 });
    series.push({ label: ui('current_run'), color: CUR, values: S.run.v[name], width: 1.7 });
    chart(el, { times: S.run.t, series, height: el.clientHeight || 40, compact: true });
  }
}

function loopsHTML() {
  if (!S.st.loops.length) return `<p class="empty">${esc(ui('no_loops'))}</p>`;
  const name = { '+': ui('reinforcing'), '-': ui('balancing') };
  return (
    '<div class="loops">' +
    S.st.loops
      .map((lp) => {
        const k = lp.id[0];
        const what = name[lp.polarity] || ui('undetermined');
        return `<button type="button" class="loop-item${S.stickyLoop === lp.id ? ' on' : ''}" data-loop="${esc(lp.id)}"><span class="badge ${esc(
          k,
        )}">${esc(lp.id)}</span><span><span class="path">${esc(lp.path)}</span><span class="what">${esc(what)}${
          lp.delayed ? ' · ⧗' : ''
        }</span></span></button>`;
      })
      .join('') +
    '</div>'
  );
}

export function drawPanel() {
  const panel = $('#panel');
  if (!S.st || !S.run) return;
  const st = S.st;
  if (!S.sel) {
    const stocks = st.stocks.filter((s) => S.run.v[s]);
    panel.innerHTML =
      `<div class="card intro">${st.description ? `<p>${esc(st.description)}</p>` : ''}<p class="hint">${esc(ui('hint'))}</p></div>` +
      (stocks.length
        ? `<div class="card"><h3>${esc(ui('stocks'))}</h3><div class="minis${stocks.length < 3 ? ' wide' : ''}">${stocks
            .map((s) => miniHTML(s, null))
            .join('')}</div></div>`
        : '') +
      `<div class="card"><h3>${esc(ui('loops'))}</h3>${loopsHTML()}</div>`;
    drawMinis(panel);
    return;
  }
  const name = S.sel;
  const el = st.elements[name];
  const kindName = ui('kind_' + el.kind);
  const arr = S.run.v[name];
  const unit = el.unit ? `<span class="unit">${esc(el.unit)}</span>` : '';
  let html = `<div class="card head"><div class="row"><span class="kind ${esc(el.kind)}">${esc(kindName)}</span><button type="button" class="close" data-close aria-label="×">×</button></div><h2>${esc(
    el.label,
  )}</h2>`;
  if (arr) {
    html += `<div class="now"><b data-now="${esc(name)}"></b>${unit}<span class="at"></span></div><div class="vs"></div></div>`;
    const series = seriesFor(name);
    html += `<div class="card"><div class="chart" data-main></div>${legendHTML(series)}</div>`;
  } else if (st.constants[name]) {
    const c = st.constants[name];
    html += `<div class="now"><b>${fmt(S.params[name])}</b>${unit}</div><div class="vs">${esc(
      ui('vs_default').replace('{v}', fmt(c.value)),
    )}</div>${
      c.step === null ? '' : `<p class="range">${esc(ui('range'))}: ${fmt(c.min)} – ${fmt(c.max)}</p>`
    }</div>`;
  } else if (el.kind === 'lookup' && el.points) {
    html += `${unit}</div><div class="card"><h3>${esc(ui('lookup'))}</h3><div class="chart" data-lookup></div></div>`;
  } else {
    html += `${unit}</div>`;
  }
  html += `<div class="card eq"><h3>${esc(ui('equation'))}</h3><code>${eqHTML(el.equation || '')}</code>${
    el.doc ? `<p class="doc">${esc(el.doc)}</p>` : ''
  }</div>`;
  if (el.kind === 'stock') {
    const flows = Object.entries(st.flows).filter(([, f]) => f.target === name || f.source === name);
    if (flows.length)
      html += `<div class="card"><h3>${esc(ui('flows'))}</h3><div class="minis">${flows
        .map(([f, fl]) => miniHTML(f, fl.target === name ? '+' : '-'))
        .join('')}</div></div>`;
  }
  const causes = st.links.filter((l) => l.target === name && l.kind === 'info');
  causes.sort((a, b) => (st.constants[a.source] ? 1 : 0) - (st.constants[b.source] ? 1 : 0));
  if (causes.length)
    html += `<div class="card"><h3>${esc(ui('causes'))}</h3><div class="minis">${causes
      .map((l) => miniHTML(l.source, l.polarity))
      .join('')}</div></div>`;
  if (el.kind === 'const') {
    const effects = st.links.filter((l) => l.source === name);
    if (effects.length)
      html += `<div class="card"><h3>${esc(ui('effects'))}</h3><div class="minis">${effects
        .map((l) => miniHTML(l.target, l.polarity))
        .join('')}</div></div>`;
  }
  const mine = st.loops.filter((lp) => lp.variables.includes(name));
  if (mine.length) {
    const all = st.loops;
    st.loops = mine;
    html += `<div class="card"><h3>${esc(ui('loops'))}</h3>${loopsHTML()}</div>`;
    st.loops = all;
  }
  panel.innerHTML = html;
  const main = $('[data-main]', panel);
  if (main) chart(main, { times: S.run.t, series: seriesFor(name), pick: setTime });
  const lk = $('[data-lookup]', panel);
  if (lk) {
    const xs = el.points.map((p) => p[0]);
    chart(lk, {
      times: xs,
      series: [{ label: el.label, color: '#7048c6', values: el.points.map((p) => p[1]), width: 2 }],
      cursor: false,
      xlabel: 'x',
    });
  }
  drawMinis(panel);
}

export function bindPanel() {
  const panel = $('#panel');
  panel.addEventListener('click', (e) => {
    const close = e.target.closest('[data-close]');
    if (close) return select(null);
    const loop = e.target.closest('[data-loop]');
    if (loop) return toggleLoop(loop.dataset.loop);
    const v = e.target.closest('[data-var]');
    if (v) {
      e.preventDefault();
      select(v.dataset.var);
    }
  });
  panel.addEventListener('pointerover', (e) => {
    const loop = e.target.closest('[data-loop]');
    if (!S.stickyLoop) showLoop(loop ? loop.dataset.loop : null);
  });
  panel.addEventListener('pointerleave', () => {
    if (!S.stickyLoop) showLoop(null);
  });
}
