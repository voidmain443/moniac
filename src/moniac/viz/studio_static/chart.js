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

// About how wide ``text`` is at the size of a label at a line end; Hangul and CJK are
// about one em wide.
export function textWidth(text) {
  let w = 0;
  for (const ch of String(text)) w += /[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3\u2e80-\u9fff]/.test(ch) ? 10.5 : 6.1;
  return w;
}

// ``text`` cut with an ellipsis to about ``width`` pixels.
export function shorten(text, width) {
  let s = String(text);
  if (textWidth(s) <= width) return s;
  while (s && textWidth(s + '…') > width) s = Array.from(s).slice(0, -1).join('');
  return s + '…';
}

// The labels at the ends of lines that fit: ``items`` have the ``y`` of their line's end, in
// the order the lines are drawn. From the top, a label moves down a little to clear the one
// above it; one that would stand farther than ``gap`` from its line, or below ``bottom``, is
// left out (the legend names it). Of lines that end at one place, the one drawn last, which
// is the one the reader sees, gets the label.
export function placeEnds(items, top, bottom, gap = 11) {
  const out = [];
  let last = -Infinity;
  const order = items.map((it, k) => ({ ...it, k })).filter((i) => Number.isFinite(i.y));
  for (const it of order.sort((a, b) => a.y - b.y || b.k - a.k)) {
    const ly = Math.max(it.y, last + gap, top + 3);
    if (ly > bottom || ly - it.y > gap * 0.75) continue;
    const { k, ...rest } = it;
    out.push({ ...rest, ly });
    last = ly;
  }
  return out;
}

function lastValue(times, values) {
  for (let i = values.length - 1; i >= 0; i--) if (values[i] !== null && Number.isFinite(values[i])) return [times[i], values[i]];
  return null;
}

function nearest(times, t) {
  let lo = 0;
  let hi = times.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (times[mid] < t) lo = mid;
    else hi = mid;
  }
  return Math.abs(times[lo] - t) <= Math.abs(times[hi] - t) ? lo : hi;
}

// A series is ``{label, color, values, width}`` with, optionally, its own ``times``, a
// ``dash`` pattern, an ``opacity`` and an ``end``: the label at the end of its line.
// ``opt.pick(i)`` is called with the index of the time a click on the chart points at;
// ``opt.dots`` are the series that the time of the player marks in a small chart.
export function chart(el, opt) {
  const { times, series, height = 190, compact = false, cursor = true } = opt;
  const W = Math.max(120, Math.floor(el.clientWidth || 320));
  const H = height;
  const m = compact ? { l: 2, r: 2, t: 3, b: 3 } : { l: 50, r: 12, t: 10, b: 24 };
  const ends = compact ? [] : series.filter((s) => s.end);
  const endW = Math.min(84, Math.max(0, ...ends.map((s) => textWidth(s.end))));
  if (ends.length) m.r = 12 + endW;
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
      `<path d="${pathOf(s.times || times, s.values, X, Y, compact ? 120 : 600)}" fill="none" stroke="${s.color}" stroke-width="${
        compact ? Math.min(1.7, s.width) : s.width
      }"${s.dash ? ` stroke-dasharray="${s.dash}"` : ''}${s.opacity ? ` stroke-opacity="${s.opacity}"` : ''} stroke-linejoin="round" stroke-linecap="${
        s.dash ? 'butt' : 'round'
      }"/>`,
    );
  if (ends.length) {
    const items = [];
    for (const s of ends) {
      const p = lastValue(s.times || times, s.values);
      if (p) items.push({ y: Y(p[1]), x: X(p[0]), text: s.end });
    }
    for (const it of placeEnds(items, m.t, H - m.b))
      parts.push(
        (Math.abs(it.ly - it.y) > 0.5
          ? `<line class="lead" x1="${(it.x + 1).toFixed(1)}" y1="${it.y.toFixed(1)}" x2="${(it.x + 5).toFixed(1)}" y2="${it.ly.toFixed(1)}"/>`
          : '') +
          `<text class="end" x="${(it.x + 6).toFixed(1)}" y="${(it.ly + 3.5).toFixed(1)}">${esc(shorten(it.text, endW))}</text>`,
      );
  }
  if (cursor) parts.push(`<line class="cursor" x1="-9" x2="-9" y1="${m.t}" y2="${H - m.b}"/>`);
  const dots = compact && cursor ? opt.dots || series.slice(-1) : [];
  for (const s of dots) parts.push(`<circle class="dot" r="2.4" cx="-9" cy="-9" fill="${s.color}"/>`);
  if (!compact)
    parts.push(
      `<g class="hover" visibility="hidden"><line class="hline" y1="${m.t}" y2="${H - m.b}"/></g>` +
        `<rect class="hit" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent"/>`,
    );
  parts.push('</svg>');
  el.innerHTML = parts.join('');
  const svg = el.firstChild;
  const cur = $('.cursor', svg);
  const marks = Array.from(svg.querySelectorAll('.dot'));
  el._time = cursor
    ? (i) => {
        const k = Math.min(i, times.length - 1);
        const x = X(times[k]).toFixed(1);
        cur.setAttribute('x1', x);
        cur.setAttribute('x2', x);
        dots.forEach((s, j) => {
          const v = s.values[s.times ? nearest(s.times, times[k]) : k];
          if (v === null || v === undefined || !Number.isFinite(v)) marks[j].setAttribute('cx', -9);
          else {
            marks[j].setAttribute('cx', x);
            marks[j].setAttribute('cy', Y(v).toFixed(1));
          }
        });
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
    c.setAttribute('r', s.dash ? 2.6 : 3.4);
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
    return nearest(times, t0 + ((x - m.l) / (W - m.l - m.r)) * (t1 - t0));
  };
  hit.addEventListener('pointermove', (e) => {
    const i = indexAt(e);
    const x = X(times[i]);
    g.setAttribute('visibility', 'visible');
    hl.setAttribute('x1', x);
    hl.setAttribute('x2', x);
    const rows = [];
    series.forEach((s, k) => {
      const v = s.values[s.times ? nearest(s.times, times[i]) : i];
      if (v === null || v === undefined) {
        dots[k].setAttribute('cx', -9);
        return;
      }
      dots[k].setAttribute('cx', x);
      dots[k].setAttribute('cy', Y(v));
      rows.unshift(
        `<div class="row${s.dash ? ' faint' : ''}"><i style="background:${s.color}"></i><span>${esc(s.label)}</span>${fmt(v)}</div>`,
      );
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
