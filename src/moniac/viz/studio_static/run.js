/* moniac studio · a run: asking the server for one after a constant changes, and
   drawing it into the diagram, the side panel and the time bar. */
import { api } from './api.js';
import { pathOf, sparkX } from './chart.js';
import { fmt, table } from './format.js';
import { $, $$, S, changedParams, toast, ui } from './page.js';
import { drawPanel } from './panel.js';
import { drawTime } from './player.js';

export function scheduleRun() {
  if (S.busy) {
    S.pending = true;
    return;
  }
  S.busy = true;
  api('api/run', { params: changedParams() })
    .then((run) => {
      S.run = run;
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

function computeScales() {
  S.scale = table();
  S.flowMax = table();
  const base = S.st.baseline.v;
  const cur = S.run.v;
  for (const name of Object.keys(cur)) {
    let lo = Infinity;
    let hi = -Infinity;
    for (const arr of [cur[name], base[name] || []])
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
    S.scale[name] = [lo, hi];
    if (S.st.flows[name]) {
      let m = 0;
      for (const v of cur[name]) if (v !== null && Math.abs(v) > m) m = Math.abs(v);
      S.flowMax[name] = m;
    }
  }
}

function drawSparks() {
  const base = S.st.baseline.v;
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
    if (!cur[name]) continue;
    const [lo, hi] = S.scale[name];
    const X = sparkX(g);
    const Y = (v) => h - ((v - lo) / (hi - lo)) * h;
    $('.sp-cur', g).setAttribute('d', pathOf(S.run.t, cur[name], X, Y, 150));
    $('.sp-base', g).setAttribute('d', base[name] ? pathOf(S.st.baseline.t, base[name], X, Y, 150) : '');
  }
}

export function drawSliders() {
  if (!S.svg) return;
  for (const g of $$('g.slider', S.svg)) {
    const name = g.dataset.var;
    const c = S.st.constants[name];
    if (!c || c.step === null) continue;
    const v = S.params[name];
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
    knob.setAttribute('aria-valuetext', `${fmt(v)} ${(S.st.elements[name] || {}).unit || ''}`.trim());
    const node = g.closest('.node');
    const val = $('text.val', node);
    if (val) val.textContent = fmt(v);
    node.classList.toggle('changed', v !== c.value);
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
  scheduleRun();
}
