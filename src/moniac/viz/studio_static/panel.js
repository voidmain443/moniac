/* moniac studio · the side panel: the chosen variable with its chart, equation, causes
   and loops, and the selection and loop highlight that the panel and the diagram share.
   A variable with dimensions has a line for each shown element, and the panel lets the
   reader choose them; a module has a card that opens and closes it. */
import { chart } from './chart.js';
import {
  COLORS,
  alongOf,
  colorOf,
  dimsOf,
  focusKey,
  hasRun,
  keyText,
  keysOf,
  lines,
  shownOf,
  caption,
  toggleShown,
} from './dims.js';
import { esc, fmt } from './format.js';
import { $, $$, BASE, CUR, S, baseName, hooks, paramLabel, toast, ui } from './page.js';
import { drawTime, setTime } from './player.js';

const LONG_LIST = 24; // a dimension with more elements gets a box to narrow its list
const LISTED = 40; // the elements, or the sliders of a constant, that the panel lists at once

// ---------------------------------------------------------------- selection and loops
// ``name`` is a variable, a module, or an element of a variable (``population[capital]``),
// which selects the variable and shows the element.
export function select(name, quiet) {
  if (name && !S.st.elements[name] && !S.st.modules[name]) {
    const of = focusKey(name);
    name = of && S.st.elements[of] ? of : null;
    if (name) hooks.dims();
  }
  S.sel = name;
  if (S.svg) {
    for (const n of $$('g.node', S.svg)) n.classList.toggle('sel', n.dataset.var === name);
    for (const f of $$('g.frame', S.svg)) f.classList.toggle('sel', f.dataset.module === name);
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

// ---------------------------------------------------------------- series
function seriesFor(name) {
  if (dimsOf(name)) return lineSeries(name, false);
  const out = [];
  const b = S.base.v[name];
  if (b) out.push({ label: baseName(), color: BASE, values: b, times: S.base.t, width: 1.7 });
  for (const p of S.pins)
    if (p.run.v[name]) out.push({ label: paramLabel(p.params), color: p.color, values: p.run.v[name], times: p.run.t, width: 1.7 });
  if (S.run.v[name]) out.push({ label: ui('current_run'), color: CUR, values: S.run.v[name], width: 2.3 });
  return out;
}

// The lines of a variable with dimensions: the run it is compared with dashed, the kept
// runs dotted and the current run solid on top, each in the colour of its element.
function lineSeries(name, compact) {
  const ls = lines(name);
  const out = [];
  for (const l of ls) {
    const b = S.base.v[l.key];
    if (b)
      out.push(
        compact
          ? { label: l.el, color: BASE, values: b, times: S.base.t, width: 1.2 }
          : { label: `${l.el} · ${baseName()}`, color: l.color, values: b, times: S.base.t, width: 1.3, dash: '4 3', opacity: 0.8 },
      );
    if (!compact)
      for (const p of S.pins)
        if (p.run.v[l.key])
          out.push({
            label: `${l.el} · ${paramLabel(p.params)}`,
            color: l.color,
            values: p.run.v[l.key],
            times: p.run.t,
            width: 1.4,
            dash: '1.2 2.6',
          });
  }
  for (const l of ls)
    if (S.run.v[l.key]) out.push({ label: l.el, color: l.color, values: S.run.v[l.key], width: compact ? 1.6 : 2.2, end: l.el, main: true });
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

// The elements by their colour, then what each style of line stands for.
function lineLegendHTML(name) {
  const els = lines(name).map((l) => `<span><i style="background:${l.color}"></i>${esc(l.el)}</span>`);
  const runs = [
    `<span><i class="ls solid"></i>${esc(ui('current_run'))}</span>`,
    `<span><i class="ls dashed"></i>${esc(baseName())}</span>`,
  ];
  if (S.pins.length) runs.push(`<span><i class="ls dotted"></i>${esc(ui('kept_runs'))}</span>`);
  const at = caption(name);
  return (
    `<div class="legend">${els.join('')}</div>` +
    (at ? `<p class="at-note">${esc(at)}</p>` : '') +
    `<div class="legend styles">${runs.join('')}</div>`
  );
}

// Names in an equation link to their variables; a name of a module variable has dots.
function eqHTML(text) {
  const re = /[\p{L}_][\p{L}\p{N}\p{M}_]*(?:\.[\p{L}_][\p{L}\p{N}\p{M}_]*)*/gu;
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

// The values of a constant with dimensions now: one number, or the smallest and largest.
function spanText(name) {
  const vs = keysOf(name).map((k) => S.params[k]);
  if (!vs.length) return '';
  const lo = Math.min(...vs);
  const hi = Math.max(...vs);
  return lo === hi ? fmt(lo) : `${fmt(lo)} … ${fmt(hi)}`;
}

function changedConst(name) {
  return keysOf(name).some((k) => S.params[k] !== S.st.constants[k].value);
}

function miniHTML(name, pol) {
  const el = S.st.elements[name];
  if (!el) return '';
  const sign = pol === '+' ? '+' : pol === '-' ? '−' : pol === '±' ? '±' : '';
  const dims = dimsOf(name);
  if (el.kind === 'const' || !hasRun(name)) {
    const c = S.st.constants[name];
    const keyed = dims && el.kind === 'const' && keysOf(name).length;
    const v = c ? S.params[name] : null;
    const changed = keyed ? changedConst(name) : c && v !== c.value;
    const text = keyed ? spanText(name) : c ? fmt(v) : el.kind === 'lookup' ? ui('kind_lookup') : el.equation;
    return `<button type="button" class="mini${changed ? ' changed' : ''}" data-var="${esc(name)}"><span class="top-row"><span class="pol">${sign}</span><span class="lab">${esc(
      el.label,
    )}</span><span class="v">${esc(text)}</span></span></button>`;
  }
  const v = dims ? `<span class="v dimtag">[${esc(dims.join(', '))}]</span>` : `<span class="v" data-now="${esc(name)}"></span>`;
  return `<button type="button" class="mini" data-var="${esc(name)}"><span class="top-row"><span class="pol">${sign}</span><span class="lab">${esc(
    el.label,
  )}</span>${v}</span><span class="chart" data-mini="${esc(name)}"></span></button>`;
}

function drawMinis(root) {
  for (const el of $$('[data-mini]', root)) {
    const name = el.dataset.mini;
    const height = el.clientHeight || 40;
    if (dimsOf(name)) {
      const series = lineSeries(name, true);
      chart(el, { times: S.run.t, series, height, compact: true, dots: series.filter((s) => s.main) });
      continue;
    }
    const series = [];
    if (S.base.v[name]) series.push({ label: baseName(), color: BASE, values: S.base.v[name], times: S.base.t, width: 1.4 });
    series.push({ label: ui('current_run'), color: CUR, values: S.run.v[name], width: 1.7 });
    chart(el, { times: S.run.t, series, height, compact: true });
  }
}

function loopsHTML(loops) {
  if (!loops.length) return `<p class="empty">${esc(ui('no_loops'))}</p>`;
  const name = { '+': ui('reinforcing'), '-': ui('balancing') };
  return (
    '<div class="loops">' +
    loops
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

// ---------------------------------------------------------------- elements of a dimension
// The values of the lines of a variable at the time of the player (player.js fills them).
function nowRowsHTML(name) {
  return (
    '<div class="els">' +
    lines(name)
      .map(
        (l) =>
          `<div class="el-row"><i style="background:${l.color}"></i><span class="lab" title="${esc(l.el)}">${esc(
            l.el,
          )}</span><b data-now="${esc(l.key)}"></b><span class="pc" data-vs="${esc(l.key)}"></span></div>`,
      )
      .join('') +
    '</div>'
  );
}

function chooserHTML(name) {
  const dims = dimsOf(name);
  const along = alongOf(name);
  let h = `<div class="card choose"><h3>${esc(ui('elements'))}</h3>`;
  if (dims.length > 1) {
    h += `<label class="pick"><span>${esc(ui('lines_by'))}</span><select data-along="${esc(name)}">${dims
      .map((d) => `<option value="${esc(d)}"${d === along ? ' selected' : ''}>${esc(d)}</option>`)
      .join('')}</select></label>`;
    for (const d of dims)
      if (d !== along)
        h += `<label class="pick"><span>${esc(d)}</span><select data-at="${esc(d)}">${S.st.dims[d].elements
          .map((e) => `<option${e === S.at[d] ? ' selected' : ''}>${esc(e)}</option>`)
          .join('')}</select></label>`;
  }
  const info = S.st.dims[along];
  if (info.elements.length > LONG_LIST)
    h += `<input type="search" class="find" data-find="${esc(along)}" placeholder="${esc(ui('find'))}" aria-label="${esc(
      ui('find'),
    )}" value="${esc(S.find[along] || '')}">`;
  return h + `<div class="chips" data-chips="${esc(along)}">${chipsHTML(along)}</div></div>`;
}

function chipsHTML(dim) {
  const info = S.st.dims[dim];
  const els = info.elements;
  const shown = shownOf(dim);
  const full = S.shown[dim].indexOf(null) < 0 && S.shown[dim].length < els.length;
  let pool = els;
  if (els.length > LONG_LIST) {
    const q = (S.find[dim] || '').toLocaleLowerCase();
    const found = q ? els.filter((e) => e.toLocaleLowerCase().includes(q)) : els;
    pool = [...shown.filter((e) => found.includes(e)), ...found.filter((e) => colorOf(dim, e) === null)];
  }
  const listed = pool.slice(0, LISTED);
  let h = listed
    .map((e) => {
      const c = colorOf(dim, e);
      return `<button type="button" class="elchip${c ? ' on' : ''}" data-dim="${esc(dim)}" data-el="${esc(e)}" aria-pressed="${!!c}"${
        !c && full ? ' aria-disabled="true"' : ''
      }><i${c ? ` style="background:${c}"` : ''}></i>${esc(e)}</button>`;
    })
    .join('');
  const notes = [];
  if (pool.length > listed.length) notes.push(ui('more').replace('{n}', fmt(pool.length - listed.length)));
  if (full) notes.push(ui('full').replace('{n}', COLORS.length));
  if (info.size > els.length) notes.push(ui('shown').replace('{shown}', fmt(els.length)).replace('{total}', fmt(info.size)));
  h += notes.map((n) => `<p class="note">${esc(n)}</p>`).join('');
  return h;
}

// The sliders of a constant with dimensions: one for each element that the list shows.
function valuesHTML(name) {
  const el = S.st.elements[name];
  if (!el.sliders) return `<div class="card"><h3>${esc(ui('values'))}</h3><p class="empty">${esc(ui('no_sliders'))}</p></div>`;
  const keys = keysOf(name);
  let h = `<div class="card values"><h3>${esc(ui('values'))}</h3>`;
  if (keys.length > LONG_LIST)
    h += `<input type="search" class="find" data-find-key="${esc(name)}" placeholder="${esc(ui('find'))}" aria-label="${esc(
      ui('find'),
    )}" value="${esc(S.find['\u0001' + name] || '')}">`;
  return h + `<div class="vrows" data-vrows="${esc(name)}">${valueRowsHTML(name)}</div></div>`;
}

function valueRowsHTML(name) {
  const el = S.st.elements[name];
  const colors = new Map(lines(name).map((l) => [l.key, l.color]));
  const q = (S.find['\u0001' + name] || '').toLocaleLowerCase();
  const keys = keysOf(name).filter((k) => !q || keyText(k).toLocaleLowerCase().includes(q));
  const rows = keys.slice(0, LISTED).map((k) => {
    const c = S.st.constants[k];
    const color = colors.get(k);
    const text = keyText(k);
    return `<div class="vrow${S.params[k] !== c.value ? ' changed' : ''}"><i${color ? ` style="background:${color}"` : ''}></i><span class="lab" title="${esc(
      text,
    )}">${esc(text)}</span><input type="range" data-key="${esc(k)}" min="${c.min}" max="${c.max}" step="${c.step}" value="${
      S.params[k]
    }" aria-label="${esc(`${el.label} ${text}`)}"><output data-val="${esc(k)}">${fmt(S.params[k])}</output></div>`;
  });
  if (keys.length > rows.length) rows.push(`<p class="note">${esc(ui('more').replace('{n}', fmt(keys.length - rows.length)))}</p>`);
  return rows.join('');
}

function moduleHTML(path) {
  const md = S.st.modules[path];
  const inside = Object.keys(S.st.elements).filter((n) => n.startsWith(path + '.')).length;
  const closed = S.closed.some((p) => p === path || path.startsWith(p + '.'));
  const port = (p) => {
    const name = `${path}.${p}`;
    return S.st.elements[name]
      ? `<a href="#" data-var="${esc(name)}">${esc(S.st.elements[name].label)}</a>`
      : `<span>${esc(p)}</span>`;
  };
  let h = `<div class="card head"><div class="row"><span class="kind module">${esc(ui('module'))}</span><button type="button" class="close" data-close aria-label="×">×</button></div><h2>${esc(
    md.label,
  )}</h2><p class="path"><code>${esc(path)}</code> · ${esc(ui('variables').replace('{n}', inside))}</p><button type="button" class="btn small" data-module="${esc(
    path,
  )}">${esc(ui(closed ? 'open' : 'close'))}</button></div>`;
  for (const [key, ports] of [
    ['inputs', md.inputs],
    ['outputs', md.outputs],
  ])
    if (ports.length) h += `<div class="card ports"><h3>${esc(ui(key))}</h3><p>${ports.map(port).join(' · ')}</p></div>`;
  return h;
}

// ---------------------------------------------------------------- side panel
export function drawPanel() {
  const panel = $('#panel');
  if (!S.st || !S.run) return;
  const st = S.st;
  if (!S.sel) {
    const stocks = st.stocks.filter((s) => hasRun(s));
    panel.innerHTML =
      `<div class="card intro">${st.description ? `<p>${esc(st.description)}</p>` : ''}<p class="hint">${esc(ui('hint'))}</p></div>` +
      (stocks.length
        ? `<div class="card"><h3>${esc(ui('stocks'))}</h3><div class="minis${stocks.length < 3 ? ' wide' : ''}">${stocks
            .map((s) => miniHTML(s, null))
            .join('')}</div></div>`
        : '') +
      `<div class="card"><h3>${esc(ui('loops'))}</h3>${loopsHTML(st.loops)}</div>`;
    drawMinis(panel);
    return;
  }
  const name = S.sel;
  if (st.modules[name] && !st.elements[name]) {
    panel.innerHTML = moduleHTML(name);
    return;
  }
  const el = st.elements[name];
  const kindName = ui('kind_' + el.kind);
  const dims = dimsOf(name);
  const has = hasRun(name);
  const unit = el.unit ? `<span class="unit">${esc(el.unit)}</span>` : '';
  let html = `<div class="card head"><div class="row"><span class="kind ${esc(el.kind)}">${esc(kindName)}</span>${
    dims ? `<span class="dimtag">[${esc(dims.join(', '))}]</span>` : ''
  }<button type="button" class="close" data-close aria-label="×">×</button></div><h2>${esc(el.label)}</h2>`;
  if (has && dims) {
    html += `<div class="now">${unit}<span class="at"></span></div>${nowRowsHTML(name)}</div>`;
    html += `<div class="card"><div class="chart" data-main></div>${lineLegendHTML(name)}</div>`;
    html += chooserHTML(name);
  } else if (has) {
    html += `<div class="now"><b data-now="${esc(name)}"></b>${unit}<span class="at"></span></div><div class="vs"></div></div>`;
    const series = seriesFor(name);
    html += `<div class="card"><div class="chart" data-main></div>${legendHTML(series)}</div>`;
  } else if (el.kind === 'const' && dims) {
    html += `<div class="now"><b>${esc(spanText(name) || '–')}</b>${unit}</div></div>${valuesHTML(name)}`;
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
  causes.sort((a, b) => (st.elements[a.source].kind === 'const' ? 1 : 0) - (st.elements[b.source].kind === 'const' ? 1 : 0));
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
  if (mine.length) html += `<div class="card"><h3>${esc(ui('loops'))}</h3>${loopsHTML(mine)}</div>`;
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
    const chip = e.target.closest('.elchip');
    if (chip) {
      if (!toggleShown(chip.dataset.dim, chip.dataset.el)) return toast(ui('full').replace('{n}', COLORS.length));
      return hooks.dims();
    }
    const mod = e.target.closest('[data-module]');
    if (mod) return hooks.module(mod.dataset.module);
    const v = e.target.closest('[data-var]');
    if (v) {
      e.preventDefault();
      select(v.dataset.var);
    }
  });
  panel.addEventListener('change', (e) => {
    const t = e.target;
    if (t.dataset.along !== undefined) {
      S.along[t.dataset.along] = t.value;
      hooks.dims();
    } else if (t.dataset.at !== undefined) {
      S.at[t.dataset.at] = t.value;
      hooks.dims();
    }
  });
  panel.addEventListener('input', (e) => {
    const t = e.target;
    if (t.dataset.find !== undefined) {
      S.find[t.dataset.find] = t.value;
      const box = $(`[data-chips="${CSS.escape(t.dataset.find)}"]`, panel);
      if (box) box.innerHTML = chipsHTML(t.dataset.find);
    } else if (t.dataset.findKey !== undefined) {
      S.find['\u0001' + t.dataset.findKey] = t.value;
      const box = $(`[data-vrows="${CSS.escape(t.dataset.findKey)}"]`, panel);
      if (box) box.innerHTML = valueRowsHTML(t.dataset.findKey);
    } else if (t.dataset.key !== undefined && S.st.constants[t.dataset.key]) {
      hooks.param(t.dataset.key, +t.value);
    }
  });
  // a double click on a slider, or Escape, puts the default value back
  panel.addEventListener('dblclick', (e) => {
    const t = e.target.closest('input[data-key]');
    if (t && S.st.constants[t.dataset.key]) hooks.param(t.dataset.key, S.st.constants[t.dataset.key].value);
  });
  panel.addEventListener('keydown', (e) => {
    const t = e.target;
    if (e.key === 'Escape' && t.dataset && t.dataset.key !== undefined && S.st.constants[t.dataset.key]) {
      e.stopPropagation();
      hooks.param(t.dataset.key, S.st.constants[t.dataset.key].value);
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
