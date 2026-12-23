/* moniac studio · a run: asking the server for one after a constant changes, and
   drawing it into the diagram, the side panel and the time bar. A variable with
   dimensions draws a line for each element that the page shows (dims.js). */
import { api } from './api.js';
import { pathOf, shorten, sparkX } from './chart.js';
import { dimsOf, keysOf, lines, wanted } from './dims.js';
import { fmt, table } from './format.js';
import { $, $$, BASE, NS, S, changedParams, toast, ui } from './page.js';
import { drawPanel } from './panel.js';
import { drawTime } from './player.js';

// What the page asks the server for: the constants it changed, the thought experiment it
// shows (the server applies what the experiment changes that the page has no slider for),
// the columns it draws of a large model, and the run it compares with when that changes.
export function runRequest() {
  const body = { params: changedParams() };
  if (S.exp) body.exp = S.exp;
  if (S.st.series === 'some') body.series = wanted();
  if (S.baseFor !== ownBaseline(S.exp) || S.st.series === 'some') body.base = true;
  return body;
}

// The experiment whose own baseline a run of ``exp`` is compared with: '' for the default run.
function ownBaseline(exp) {
  return exp && S.st.experiments.some((x) => x.id === exp && x.own_baseline) ? exp : '';
}

export function scheduleRun() {
  if (S.busy) {
    S.pending = true;
    return;
  }
  S.busy = true;
  const exp = S.exp || '';
  api('api/run', runRequest())
    .then((run) => {
      S.run = run;
      if (run.b) {
        S.base = run.b;
        S.baseFor = ownBaseline(exp);
      }
      $('#status').textContent = ui('ms').replace('{ms}', fmt(run.ms));
      afterRun();
    })
    .catch((err) => toast(ui('error').replace('{error}', err.message)))
    .finally(() => {
      S.busy = false;
      if (S.pending) {
        S.pending = false;
        scheduleRun();
      }
    });
}

function span(arrays) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const arr of arrays)
    for (const v of arr)
      if (v !== null) {
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
  if (!Number.isFinite(lo)) {
    lo = 0;
    hi = 1;
  }
  if (hi - lo < 1e-12 * Math.max(1, Math.abs(hi))) {
    const d = Math.abs(hi) * 0.1 || 1;
    lo -= d;
    hi += d;
  }
  return [lo, hi];
}

// One scale for every line of a variable with dimensions, so that its lines compare.
function computeScales() {
  S.scale = table();
  S.flowMax = table();
  const base = S.base.v;
  const cur = S.run.v;
  for (const name of Object.keys(S.st.elements)) {
    const keys = dimsOf(name) ? lines(name).map((l) => l.key) : [name];
    const got = keys.filter((k) => cur[k]);
    if (!got.length) continue;
    S.scale[name] = span(got.flatMap((k) => [cur[k], base[k] || []]));
    if (S.st.flows[name]) {
      let m = 0;
      for (const k of got) for (const v of cur[k]) if (v !== null && Math.abs(v) > m) m = Math.abs(v);
      S.flowMax[name] = m;
    }
  }
}

// The small graph of a variable with dimensions: the run it is compared with in grey, the
// current run in the colours of the elements, and a dot on each line for the player.
function drawLineSpark(g, name, h) {
  let box = $('g.sp-lines', g);
  if (!box) {
    box = document.createElementNS(NS, 'g');
    box.setAttribute('class', 'sp-lines');
    g.appendChild(box);
  }
  box.replaceChildren();
  $('.sp-cur', g).setAttribute('d', '');
  $('.sp-base', g).setAttribute('d', '');
  const dot = $('.sp-dot', g);
  if (dot) dot.setAttribute('visibility', 'hidden');
  if (!S.scale[name]) return;
  const [lo, hi] = S.scale[name];
  const X = sparkX(g);
  const Y = (v) => h - ((v - lo) / (hi - lo)) * h;
  const ls = lines(name);
  const add = (tag, attrs) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    box.appendChild(el);
    return el;
  };
  for (const l of ls)
    if (S.base.v[l.key])
      add('path', { d: pathOf(S.base.t, S.base.v[l.key], X, Y, 100), fill: 'none', stroke: BASE, 'stroke-width': 1 });
  for (const l of ls)
    if (S.run.v[l.key])
      add('path', { d: pathOf(S.run.t, S.run.v[l.key], X, Y, 100), fill: 'none', stroke: l.color, 'stroke-width': 1.4 });
  for (const l of ls)
    if (S.run.v[l.key]) add('circle', { class: 'ln-dot', r: 2.2, cx: 0, cy: 0, fill: l.color, 'data-key': l.key, visibility: 'hidden' });
}

function drawSparks() {
  const base = S.base.v;
  const cur = S.run.v;
  for (const g of $$('g.spark', S.svg)) {
    const name = g.dataset.var;
    const w = +g.dataset.w;
    const h = +g.dataset.h;
    const el = S.st.elements[name];
    if (el && el.kind === 'lookup' && el.points) {
      const xs = el.points.map((p) => p[0]);
      const ys = el.points.map((p) => p[1]);
      const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
      let [y0, y1] = [Math.min(...ys), Math.max(...ys)];
      if (y1 - y0 < 1e-12) [y0, y1] = [y0 - 1, y1 + 1];
      const X = (x) => ((x - x0) / (x1 - x0 || 1)) * w;
      const Y = (y) => h - ((y - y0) / (y1 - y0)) * h;
      $('.sp-cur', g).setAttribute('d', pathOf(xs, ys, X, Y));
      $('.sp-cur', g).setAttribute('stroke', '#7048c6');
      continue;
    }
    if (dimsOf(name)) {
      drawLineSpark(g, name, h);
      continue;
    }
    if (!cur[name]) continue;
    const [lo, hi] = S.scale[name];
    const X = sparkX(g);
    const Y = (v) => h - ((v - lo) / (hi - lo)) * h;
    $('.sp-cur', g).setAttribute('d', pathOf(S.run.t, cur[name], X, Y, 150));
    $('.sp-base', g).setAttribute('d', base[name] ? pathOf(S.base.t, base[name], X, Y, 150) : '');
  }
}

// The value of a constant, or of an element of one, on its slider in the diagram.
function drawKnob(g, key) {
  const c = S.st.constants[key];
  if (!c || c.step === null) return false;
  const v = S.params[key];
  const x0 = +g.dataset.x0;
  const x1 = +g.dataset.x1;
  const frac = Math.max(0, Math.min(1, (v - c.min) / (c.max - c.min || 1)));
  const x = x0 + frac * (x1 - x0);
  const knob = $('.knob', g);
  knob.setAttribute('cx', x.toFixed(1));
  $('.fill', g).setAttribute('x2', x.toFixed(1));
  knob.setAttribute('aria-valuemin', c.min);
  knob.setAttribute('aria-valuemax', c.max);
  knob.setAttribute('aria-valuenow', v);
  const unit = (S.st.elements[c.var || key] || {}).unit || '';
  knob.setAttribute('aria-valuetext', `${fmt(v)} ${unit}`.trim());
  return v !== c.value;
}

// The rows of a constant with dimensions in the diagram show the elements whose lines the
// page draws: the row ``k`` has the colour of line ``k``.
function placeRows(node, name) {
  const ls = lines(name);
  for (const g of $$('g.slider[data-row]', node)) {
    const k = +g.dataset.row;
    const l = ls[k];
    const parts = [$(`circle.dot[data-row="${k}"]`, node), $(`text.el[data-row="${k}"]`, node), $(`text.val[data-row="${k}"]`, node), g];
    const usable = l && S.st.constants[l.key];
    for (const p of parts) if (p) p.style.display = usable ? '' : 'none';
    if (!usable) {
      delete g.dataset.key;
      continue;
    }
    g.dataset.key = l.key;
    $(`circle.dot[data-row="${k}"]`, node).setAttribute('fill', l.color);
    const label = $(`text.el[data-row="${k}"]`, node);
    fitText(label, l.el, +label.dataset.w || 60);
    const title = $('title', label);
    if (title) title.textContent = l.el;
    $('.knob', g).setAttribute('aria-label', `${(S.st.elements[name] || {}).label || name} ${l.el}`);
  }
  const at = $('text.at', node);
  if (at) {
    const along = dimsOf(name)[0];
    at.textContent = dimsOf(name)
      .filter((d) => d !== along)
      .map((d) => S.at[d])
      .join(', ');
  }
}

// ``text`` in the SVG text element ``el``, cut with an ellipsis to ``room`` as the browser
// measures it.
function fitText(el, text, room) {
  const node = el.firstChild;
  node.textContent = text;
  if (!el.getComputedTextLength) {
    node.textContent = shorten(text, room);
    return;
  }
  const chars = Array.from(text);
  while (chars.length > 1 && el.getComputedTextLength() > room + 1) {
    chars.pop();
    node.textContent = chars.join('') + '…';
  }
}

export function drawSliders() {
  if (!S.svg) return;
  for (const node of $$('g.node.dims', S.svg)) placeRows(node, node.dataset.var);
  const changed = new Set();
  for (const g of $$('g.slider', S.svg)) {
    const key = g.dataset.key || (g.dataset.row === undefined ? g.dataset.var : null);
    if (!key) continue;
    if (drawKnob(g, key)) changed.add(g.closest('.node'));
    const node = g.closest('.node');
    const val = g.dataset.row === undefined ? $('text.val', node) : $(`text.val[data-row="${g.dataset.row}"]`, node);
    if (val) {
      val.textContent = fmt(S.params[key]);
      if (g.dataset.row !== undefined) val.classList.toggle('changed', S.params[key] !== S.st.constants[key].value);
    }
  }
  for (const node of $$('g.node.const', S.svg)) {
    const name = node.dataset.var;
    const keys = dimsOf(name) ? keysOf(name) : [];
    const on = keys.length ? keys.some((k) => S.params[k] !== S.st.constants[k].value) : changed.has(node);
    node.classList.toggle('changed', on);
  }
}

export function afterRun() {
  if (!S.run) return;
  computeScales();
  S.ti = Math.min(S.ti, S.run.t.length - 1);
  drawSliders();
  drawSparks();
  drawPanel();
  drawTime();
}

export function setParam(name, v) {
  if (S.params[name] === v) return;
  S.params[name] = v;
  drawSliders();
  const out = $(`#panel output[data-val="${CSS.escape(name)}"]`);
  if (out) {
    out.textContent = fmt(v);
    const input = $(`#panel input[data-key="${CSS.escape(name)}"]`);
    if (input && +input.value !== v) input.value = v;
    out.closest('.vrow').classList.toggle('changed', v !== S.st.constants[name].value);
  }
  scheduleRun();
}
