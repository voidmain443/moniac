/* moniac studio · line charts as SVG: the path of a series, the ticks of an axis, the
   chart of the side panel and the small graphs. */
import { esc, fmt } from './format.js';
import { $, NS, S, hideTip, showTipAt, ui } from './page.js';

export function pathOf(times, values, X, Y, maxPts = 0) {
  const n = values.length;
  const step = maxPts && n > maxPts ? Math.ceil(n / maxPts) : 1;
  const idx = [];
  for (let i = 0; i < n; i += step) idx.push(i);
  if (n && idx[idx.length - 1] !== n - 1) idx.push(n - 1);
  let d = '';
  let pen = false;
  for (const i of idx) {
    const v = values[i];
    if (v === null || !Number.isFinite(v)) {
      pen = false;
      continue;
    }
    d += `${pen ? 'L' : 'M'}${X(times[i]).toFixed(1)},${Y(v).toFixed(1)}`;
    pen = true;
  }
  return d;
}

export function sparkX(g) {
  const w = +g.dataset.w;
  const t = S.run.t;
  const t0 = t[0];
  const t1 = t[t.length - 1];
  return (x) => ((x - t0) / (t1 - t0 || 1)) * w;
}

export function niceTicks(lo, hi, n) {
  const span = hi - lo;
  if (!(span > 0)) return [lo];
  const raw = span / n;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => span / s <= n) || 10 * mag;
  const out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

// ``opt.pick(i)`` is called with the index of the time a click on the chart points at.
export function chart(el, opt) {
  const { times, series, height = 190, compact = false, cursor = true } = opt;
  const W = Math.max(120, Math.floor(el.clientWidth || 320));
  const H = height;
  const m = compact ? { l: 2, r: 2, t: 3, b: 3 } : { l: 50, r: 12, t: 10, b: 24 };
  let lo = Infinity;
  let hi = -Infinity;
  for (const s of series)
    for (const v of s.values)
      if (v !== null && Number.isFinite(v)) {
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
  if (!compact) {
    const pad = (hi - lo) * 0.05;
    lo -= pad;
    hi += pad;
  }
  const t0 = times[0];
  const t1 = times[times.length - 1];
  const X = (t) => m.l + ((t - t0) / (t1 - t0 || 1)) * (W - m.l - m.r);
  const Y = (v) => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
  const parts = [`<svg class="ch" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`];
  if (!compact) {
    for (const v of niceTicks(lo, hi, 4))
      parts.push(
        `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/>` +
          `<text class="tick" x="${m.l - 6}" y="${(Y(v) + 3.5).toFixed(1)}" text-anchor="end">${fmt(v)}</text>`,
      );
    for (const t of niceTicks(t0, t1, 5))
      parts.push(`<text class="tick" x="${X(t).toFixed(1)}" y="${H - 6}" text-anchor="middle">${fmt(t)}</text>`);
    parts.push(`<line class="axis" x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}"/>`);
  }
  for (const s of series)
    parts.push(
      `<path d="${pathOf(times, s.values, X, Y, compact ? 120 : 600)}" fill="none" stroke="${s.color}" stroke-width="${
        compact ? Math.min(1.7, s.width) : s.width
      }" stroke-linejoin="round" stroke-linecap="round"/>`,
    );
  if (cursor) parts.push(`<line class="cursor" x1="-9" x2="-9" y1="${m.t}" y2="${H - m.b}"/>`);
  if (cursor && compact) parts.push('<circle class="dot" r="2.4" cx="-9" cy="-9"/>');
  if (!compact)
    parts.push(
      `<g class="hover" visibility="hidden"><line class="hline" y1="${m.t}" y2="${H - m.b}"/></g>` +
        `<rect class="hit" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent"/>`,
    );
  parts.push('</svg>');
  el.innerHTML = parts.join('');
  const svg = el.firstChild;
  const cur = $('.cursor', svg);
  const dot = $('.dot', svg);
  const main = series[series.length - 1];
  el._time = cursor
    ? (i) => {
        const k = Math.min(i, times.length - 1);
        const x = X(times[k]).toFixed(1);
        cur.setAttribute('x1', x);
        cur.setAttribute('x2', x);
        if (dot && main) {
          const v = main.values[k];
          if (v === null) dot.setAttribute('cx', -9);
          else {
            dot.setAttribute('cx', x);
            dot.setAttribute('cy', Y(v).toFixed(1));
          }
        }
      }
    : null;
  if (el._time) el._time(S.ti);
  if (!compact) hoverChart(svg, times, series, X, Y, m, W, opt.xlabel, opt.pick);
}

function hoverChart(svg, times, series, X, Y, m, W, xlabel, pick) {
  const g = $('.hover', svg);
  const hl = $('.hline', svg);
  const hit = $('.hit', svg);
  const dots = series.map((s) => {
    const c = document.createElementNS(NS, 'circle');
    c.setAttribute('r', 3.4);
    c.setAttribute('fill', s.color);
    c.setAttribute('stroke', '#fff');
    c.setAttribute('stroke-width', 1.5);
    g.appendChild(c);
    return c;
  });
  const t0 = times[0];
  const t1 = times[times.length - 1];
  const indexAt = (e) => {
    const r = svg.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    const t = t0 + ((x - m.l) / (W - m.l - m.r)) * (t1 - t0);
    let lo = 0;
    let hi = times.length - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (times[mid] < t) lo = mid;
      else hi = mid;
    }
    return Math.abs(times[lo] - t) <= Math.abs(times[hi] - t) ? lo : hi;
  };
  hit.addEventListener('pointermove', (e) => {
    const i = indexAt(e);
    const x = X(times[i]);
    g.setAttribute('visibility', 'visible');
    hl.setAttribute('x1', x);
    hl.setAttribute('x2', x);
    const rows = [];
    series.forEach((s, k) => {
      const v = s.values[i];
      if (v === null) {
        dots[k].setAttribute('cx', -9);
        return;
      }
      dots[k].setAttribute('cx', x);
      dots[k].setAttribute('cy', Y(v));
      rows.unshift(`<div class="row"><i style="background:${s.color}"></i><span>${esc(s.label)}</span>${fmt(v)}</div>`);
    });
    const head = xlabel ? `${esc(xlabel)} ${fmt(times[i])}` : `${ui('time')} ${fmt(times[i])} ${esc(S.st.time.unit)}`;
    showTipAt(e.clientX, e.clientY, `<b>${head}</b>${rows.join('')}`);
  });
  hit.addEventListener('pointerleave', () => {
    g.setAttribute('visibility', 'hidden');
    hideTip();
  });
  if (pick)
    hit.addEventListener('click', (e) => {
      pick(indexAt(e));
    });
}
