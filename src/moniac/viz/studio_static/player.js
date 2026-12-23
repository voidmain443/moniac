/* moniac studio · time: the moment shown in the diagram, the time bar and the side
   panel, and the player that runs through a simulation. */
import { sparkX } from './chart.js';
import { dimsOf, lines } from './dims.js';
import { esc, fmt, pct } from './format.js';
import { $, $$, PLAY_SECONDS, S, ui } from './page.js';

// The largest value of the lines of a variable at the time ``i``: how much a flow with
// dimensions flows in the diagram.
function valueAt(name, i) {
  if (!dimsOf(name)) return S.run.v[name] ? S.run.v[name][i] : null;
  let m = null;
  for (const l of lines(name)) {
    const v = S.run.v[l.key] ? S.run.v[l.key][i] : null;
    if (v !== null && v !== undefined && (m === null || Math.abs(v) > Math.abs(m))) m = v;
  }
  return m;
}

export function drawTime() {
  if (!S.run || !S.svg) return;
  const t = S.run.t;
  const i = Math.min(S.ti, t.length - 1);
  const cur = S.run.v;
  for (const g of $$('g.spark', S.svg)) {
    const dot = $('.sp-dot', g);
    if (dimsOf(g.dataset.var)) {
      const [lo, hi] = S.scale[g.dataset.var] || [0, 1];
      const h = +g.dataset.h;
      const x = sparkX(g)(t[i]).toFixed(1);
      for (const d of $$('circle.ln-dot', g)) {
        const v = cur[d.dataset.key] ? cur[d.dataset.key][i] : null;
        d.setAttribute('visibility', v === null || v === undefined ? 'hidden' : 'visible');
        if (v !== null && v !== undefined) {
          d.setAttribute('cx', x);
          d.setAttribute('cy', (h - ((v - lo) / (hi - lo)) * h).toFixed(1));
        }
      }
      continue;
    }
    const arr = cur[g.dataset.var];
    if (!dot) continue;
    if (!arr || arr[i] === null) {
      dot.setAttribute('visibility', 'hidden'); // (-99, -99) can lie inside the diagram
      continue;
    }
    dot.setAttribute('visibility', 'visible');
    const h = +g.dataset.h;
    const [lo, hi] = S.scale[g.dataset.var];
    dot.setAttribute('cx', sparkX(g)(t[i]).toFixed(1));
    dot.setAttribute('cy', (h - ((arr[i] - lo) / (hi - lo)) * h).toFixed(1));
  }
  for (const r of $$('rect.level', S.svg)) {
    const name = r.closest('.node').dataset.var;
    const arr = cur[name];
    if (!arr) continue; // a stock with dimensions has one level for each element: none here
    const [lo, hi] = S.scale[name];
    const lo0 = Math.min(0, lo);
    const top = +r.dataset.top;
    const bottom = +r.dataset.bottom;
    const v = arr[i];
    const frac = v === null ? 0 : Math.max(0, Math.min(1, (v - lo0) / (hi - lo0 || 1)));
    const hgt = frac * (bottom - top);
    r.setAttribute('y', (bottom - hgt).toFixed(1));
    r.setAttribute('height', hgt.toFixed(1));
  }
  for (const node of $$('g.node.stock, g.node.flow', S.svg)) {
    const val = $('text.val', node);
    const arr = cur[node.dataset.var];
    if (val && arr) val.textContent = fmt(arr[i]);
  }
  for (const p of $$('g.pipe', S.svg)) {
    const line = $('.flowline', p);
    if (!line || !S.scale[p.dataset.var]) continue;
    const r = Math.abs(valueAt(p.dataset.var, i) || 0) / (S.flowMax[p.dataset.var] || 1);
    line.style.opacity = S.playing && !S.reduceMotion && r > 1e-6 ? String(0.35 + 0.65 * r) : '0';
  }
  const range = $('#time');
  range.max = t.length - 1;
  range.value = i;
  const unit = S.st.time.unit ? ' ' + S.st.time.unit : '';
  $('#tlabel').textContent = `${ui('time')} ${fmt(t[i])} / ${fmt(t[t.length - 1])}${unit}`;
  for (const el of $$('#panel .chart')) if (el._time) el._time(i);
  for (const el of $$('#panel [data-now]')) {
    const arr = cur[el.dataset.now];
    if (arr) el.textContent = fmt(arr[i]);
  }
  for (const el of $$('#panel [data-vs]')) el.innerHTML = pctText(el.dataset.vs, i);
  const head = $('#panel .vs');
  if (head && S.sel && cur[S.sel]) head.innerHTML = vsText(S.sel, i);
  const at = $('#panel .at');
  if (at) at.textContent = ui('at').replace('{t}', fmt(t[i]) + unit);
}

// The value of the run compared with at the time ``i``, by the index of the nearest time:
// an experiment's baseline can have times of its own.
function baseAt(key, i) {
  const b = S.base.v[key];
  if (!b) return null;
  if (S.base.t === S.run.t || S.base.t.length === S.run.t.length) return b[i];
  const t = S.run.t[i];
  let k = 0;
  while (k < S.base.t.length - 1 && Math.abs(S.base.t[k + 1] - t) <= Math.abs(S.base.t[k] - t)) k++;
  return b[k];
}

function pctText(key, i) {
  const b = baseAt(key, i);
  const p = S.run.v[key] && b !== null ? pct(S.run.v[key][i], b) : '';
  return p ? `<span class="${p.startsWith('+') ? 'up' : 'down'}">${p}</span>` : '';
}

function vsText(name, i) {
  const b = baseAt(name, i);
  if (b === null) return '';
  const p = pct(S.run.v[name][i], b);
  const cls = p.startsWith('+') ? 'up' : 'down';
  const text = S.baseFor ? ui('vs_base').replace('{v}', fmt(b)) : ui('vs_default').replace('{v}', fmt(b));
  return esc(text) + (p ? ` <span class="${cls}">${p}</span>` : '');
}

export function setTime(i) {
  S.ti = Math.max(0, Math.min(i, S.run.t.length - 1));
  S.tf = S.ti;
  drawTime();
}

export function play(on) {
  S.playing = on === undefined ? !S.playing : on;
  if (S.playing && S.ti >= S.run.t.length - 1) S.ti = 0;
  S.tf = S.ti;
  document.body.classList.toggle('playing', S.playing);
  $('#play').setAttribute('aria-label', ui(S.playing ? 'pause' : 'play'));
  drawTime();
  if (S.playing) {
    S.last = performance.now();
    requestAnimationFrame(tick);
  }
}

function tick(now) {
  if (!S.playing) return;
  const dt = Math.min(0.1, (now - S.last) / 1000);
  S.last = now;
  const n = S.run.t.length;
  S.tf = Math.min(n - 1, S.tf + (dt * S.speed * (n - 1)) / PLAY_SECONDS);
  const i = Math.floor(S.tf);
  if (i !== S.ti) {
    S.ti = i;
    drawTime();
  }
  flowDashes(dt);
  if (S.tf >= n - 1) {
    play(false);
    return;
  }
  requestAnimationFrame(tick);
}

function flowDashes(dt) {
  if (S.reduceMotion) return;
  for (const p of $$('g.pipe', S.svg)) {
    const f = p.dataset.var;
    const line = $('.flowline', p);
    if (!line || !S.scale[f]) continue;
    const v = valueAt(f, S.ti) || 0;
    const r = Math.abs(v) / (S.flowMax[f] || 1);
    S.dash[f] = ((S.dash[f] || 0) - Math.sign(v) * dt * (10 + 60 * r)) % 1300;
    line.style.strokeDashoffset = S.dash[f].toFixed(1);
  }
}

export function bindPlayer() {
  $('#play').addEventListener('click', () => play());
  $('#time').addEventListener('input', (e) => setTime(+e.target.value));
  $('#speed').addEventListener('change', (e) => (S.speed = +e.target.value));
}
