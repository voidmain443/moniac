/* moniac studio: the page that m.studio() serves. Plain JavaScript, no build step, no network
   access beyond the local moniac server that served it. */
(() => {
  'use strict';

  // The server writes its token and the page language into <meta> tags: the page runs no
  // inline script, so its Content-Security-Policy can allow this file alone.
  const setting = (name) => document.querySelector(`meta[name="moniac-${name}"]`)?.content || '';
  const CFG = { token: setting('token'), lang: setting('lang') };
  const NS = 'http://www.w3.org/2000/svg';
  const CUR = '#257de0';
  const BASE = '#b8bfc8';
  const PIN_COLORS = ['#f47230', '#00b894', '#f2a600', '#ee7fac'];
  const PLAY_SECONDS = 10; // a whole run plays in ten seconds at 1x
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));

  const S = {
    lang: CFG.lang || 'en',
    st: null, // /api/state
    params: {}, // constant -> value now
    run: null, // {t, v}
    scale: {}, // variable -> [lo, hi] over this run and the default run
    flowMax: {}, // flow -> largest |value| in this run
    pins: [], // kept runs
    ti: 0,
    tf: 0,
    playing: false,
    speed: 1,
    last: 0,
    sel: null,
    hover: null,
    loop: null,
    stickyLoop: null,
    view: null,
    home: null,
    userView: false, // true once the reader pans or zooms
    ppu: 1, // screen pixels per diagram unit
    busy: false,
    pending: false,
    exp: '',
    dash: {},
    svg: null,
  };

  const ui = (k) => (S.st && S.st.ui[k]) || k;
  const esc = (s) =>
    String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  function fmt(v) {
    if (v === null || v === undefined || !Number.isFinite(v)) return '–';
    const a = Math.abs(v);
    if (a >= 1e7 || (a > 0 && a < 1e-3)) return v.toExponential(2).replace('e+', 'e');
    if (a >= 1000) return Math.round(v).toLocaleString('en-US');
    return String(Number(v.toPrecision(4)));
  }

  function pct(v, b) {
    if (v === null || b === null || !Number.isFinite(v) || !Number.isFinite(b) || Math.abs(b) < 1e-12) return '';
    const p = ((v - b) / Math.abs(b)) * 100;
    if (Math.abs(p) < 0.05) return '';
    return `${p > 0 ? '+' : ''}${Math.abs(p) >= 100 ? p.toFixed(0) : p.toFixed(1)}%`;
  }

  // ---------------------------------------------------------------- server
  async function api(path, body) {
    const opt = { headers: { 'X-Moniac-Token': CFG.token } };
    if (body !== undefined) {
      opt.method = 'POST';
      opt.headers['Content-Type'] = 'application/json';
      opt.body = JSON.stringify(body);
    }
    const res = await fetch(path, opt);
    let data;
    try {
      data = await res.json();
    } catch (e) {
      data = { error: res.statusText };
    }
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }

  let toastTimer = 0;
  function toast(text, ms = 3600) {
    const el = $('#toast');
    el.textContent = text;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (el.hidden = true), ms);
  }

  async function load(lang) {
    const st = await api('api/state?lang=' + encodeURIComponent(lang));
    const first = !S.st;
    S.st = st;
    S.lang = st.lang;
    if (first) {
      for (const [n, c] of Object.entries(st.constants)) S.params[n] = c.value;
      S.run = st.baseline;
    }
    document.documentElement.lang = st.lang;
    $('#loading').hidden = true;
    chrome();
    mount(st.svg, first);
  }

  function changedParams() {
    const out = {};
    for (const [n, c] of Object.entries(S.st.constants)) if (S.params[n] !== c.value) out[n] = S.params[n];
    return out;
  }

  function scheduleRun() {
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

  // ---------------------------------------------------------------- page chrome
  function chrome() {
    const st = S.st;
    document.title = `${st.title} · ${ui('title')}`;
    $('#title').textContent = st.title;
    $('#desc').textContent = st.description || '';
    $('#desc').title = st.description || '';
    $('#exp-label').textContent = ui('experiment');
    $('#reset').textContent = ui('reset');
    $('#pin').textContent = ui('pin');
    $('#lang').textContent = ui('other_lang');
    $('#fit').textContent = ui('fit');
    $('#save-layout').textContent = ui('save_layout');
    $('#speed-label').textContent = ui('speed');
    $('#q-tag').textContent = ui('question');
    $('#play').setAttribute('aria-label', ui(S.playing ? 'pause' : 'play'));
    const sel = $('#experiments');
    sel.innerHTML =
      `<option value="">${esc(ui('none'))}</option>` +
      st.experiments
        .map((x) => {
          const q = x.question || x.id;
          const short = q.length > 46 ? q.slice(0, 45) + '…' : q;
          return `<option value="${esc(x.id)}" title="${esc(q)}">${esc(short)}</option>`;
        })
        .join('');
    sel.value = S.exp;
    sel.parentElement.hidden = !st.experiments.length;
    banner();
    drawRuns();
  }

  function banner() {
    const x = S.st.experiments.find((e) => e.id === S.exp);
    $('#banner').hidden = !x;
    if (x) $('#question').textContent = x.question;
  }

  function paramLabel(params) {
    const parts = Object.entries(params).map(([n, v]) => `${S.st.elements[n] ? S.st.elements[n].label : n} ${fmt(v)}`);
    return parts.length ? parts.join(' · ') : ui('default_run');
  }

  function drawRuns() {
    const chips = [
      `<span class="chip"><i style="background:${CUR}"></i>${esc(ui('current_run'))}</span>`,
      `<span class="chip"><i style="background:${BASE}"></i>${esc(ui('default_run'))}</span>`,
    ];
    S.pins.forEach((p, k) =>
      chips.push(
        `<span class="chip" title="${esc(paramLabel(p.params))}"><i style="background:${p.color}"></i>${esc(
          paramLabel(p.params),
        )}<button type="button" data-unpin="${k}" aria-label="×">×</button></span>`,
      ),
    );
    if (S.pins.length > 1)
      chips.push(`<button type="button" class="chip clear" data-unpin="all">${esc(ui('clear_pins'))}</button>`);
    $('#runs').innerHTML = chips.join('');
  }

  // ---------------------------------------------------------------- diagram
  function mount(svgText, fit) {
    const stage = $('#stage');
    stage.innerHTML = svgText;
    const svg = stage.querySelector('svg');
    svg.removeAttribute('width');
    svg.removeAttribute('height');
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    S.svg = svg;
    const vb = svg.viewBox.baseVal;
    S.home = { x: vb.x, y: vb.y, w: vb.width, h: vb.height };
    if (fit || !S.view) fitView();
    else setView(S.view);
    for (const g of $$('g.slider', svg)) {
      if (!S.st.constants[g.dataset.var]) {
        const node = g.closest('.node');
        g.remove();
        const val = $('text.val', node);
        if (val) val.textContent = '= ' + (S.st.elements[node.dataset.var] || {}).equation;
      }
    }
    afterRun();
    select(S.sel, true);
    showLoop(S.stickyLoop);
  }

  function setView(v) {
    S.view = v;
    S.svg.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
    S.ppu = $('#stage').clientWidth / v.w || 1;
  }

  function fitView() {
    S.userView = false;
    const r = $('#stage').getBoundingClientRect();
    const h = S.home;
    if (!r.width || !r.height) return setView({ ...h });
    const pad = 28;
    const scale = Math.min((r.width - 2 * pad) / h.w, (r.height - 2 * pad - 30) / h.h, 1.35);
    const w = r.width / scale;
    const hh = r.height / scale;
    setView({ x: h.x + h.w / 2 - w / 2, y: h.y + h.h / 2 - hh / 2 + 12 / scale, w, h: hh });
  }

  function zoomAt(cx, cy, k) {
    const r = $('#stage').getBoundingClientRect();
    const fx = (cx - r.left) / r.width;
    const fy = (cy - r.top) / r.height;
    const v = S.view;
    const next = (r.width / v.w) * k;
    if (next < 0.12 || next > 8) return;
    const w = v.w / k;
    const h = v.h / k;
    S.userView = true;
    setView({ x: v.x + fx * (v.w - w), y: v.y + fy * (v.h - h), w, h });
  }

  function svgPoint(evt) {
    const p = S.svg.createSVGPoint();
    p.x = evt.clientX;
    p.y = evt.clientY;
    return p.matrixTransform(S.svg.getScreenCTM().inverse());
  }

  function computeScales() {
    S.scale = {};
    S.flowMax = {};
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

  function pathOf(times, values, X, Y, maxPts = 0) {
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

  function sparkX(g) {
    const w = +g.dataset.w;
    const t = S.run.t;
    const t0 = t[0];
    const t1 = t[t.length - 1];
    return (x) => ((x - t0) / (t1 - t0 || 1)) * w;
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

  function drawSliders() {
    if (!S.svg) return;
    for (const g of $$('g.slider', S.svg)) {
      const name = g.dataset.var;
      const c = S.st.constants[name];
      if (!c) continue;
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

  function drawTime() {
    if (!S.run || !S.svg) return;
    const t = S.run.t;
    const i = Math.min(S.ti, t.length - 1);
    const cur = S.run.v;
    for (const g of $$('g.spark', S.svg)) {
      const dot = $('.sp-dot', g);
      const arr = cur[g.dataset.var];
      if (!dot) continue;
      if (!arr || arr[i] === null) {
        dot.setAttribute('cx', -99);
        continue;
      }
      const h = +g.dataset.h;
      const [lo, hi] = S.scale[g.dataset.var];
      dot.setAttribute('cx', sparkX(g)(t[i]).toFixed(1));
      dot.setAttribute('cy', (h - ((arr[i] - lo) / (hi - lo)) * h).toFixed(1));
    }
    for (const r of $$('rect.level', S.svg)) {
      const name = r.closest('.node').dataset.var;
      const arr = cur[name];
      if (!arr) continue;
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
      const arr = cur[p.dataset.var];
      if (!line || !arr) continue;
      const r = Math.abs(arr[i] || 0) / (S.flowMax[p.dataset.var] || 1);
      line.style.opacity = S.playing && !reduceMotion && r > 1e-6 ? String(0.35 + 0.65 * r) : '0';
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
    const head = $('#panel .vs');
    if (head && S.sel && cur[S.sel]) head.innerHTML = vsText(S.sel, i);
    const at = $('#panel .at');
    if (at) at.textContent = ui('at').replace('{t}', fmt(t[i]) + unit);
  }

  function vsText(name, i) {
    const b = S.st.baseline.v[name];
    if (!b) return '';
    const v = S.run.v[name][i];
    const p = pct(v, b[i]);
    const cls = p.startsWith('+') ? 'up' : 'down';
    return esc(ui('vs_default').replace('{v}', fmt(b[i]))) + (p ? ` <span class="${cls}">${p}</span>` : '');
  }

  function afterRun() {
    if (!S.run) return;
    computeScales();
    S.ti = Math.min(S.ti, S.run.t.length - 1);
    drawSliders();
    drawSparks();
    drawPanel();
    drawTime();
  }

  // ---------------------------------------------------------------- selection and loops
  function select(name, quiet) {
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

  function showLoop(id) {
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

  function toggleLoop(id) {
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

  function niceTicks(lo, hi, n) {
    const span = hi - lo;
    if (!(span > 0)) return [lo];
    const raw = span / n;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => span / s <= n) || 10 * mag;
    const out = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
    return out;
  }

  function chart(el, opt) {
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
    if (!compact) hoverChart(svg, times, series, X, Y, m, W, opt.xlabel);
  }

  function hoverChart(svg, times, series, X, Y, m, W, xlabel) {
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
    if (!xlabel)
      hit.addEventListener('click', (e) => {
        setTime(indexAt(e));
      });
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

  function drawPanel() {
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
      )}</div><p class="range">${esc(ui('range'))}: ${fmt(c.min)} – ${fmt(c.max)}</p></div>`;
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
    if (main) chart(main, { times: S.run.t, series: seriesFor(name) });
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

  // ---------------------------------------------------------------- time
  function setTime(i) {
    S.ti = Math.max(0, Math.min(i, S.run.t.length - 1));
    S.tf = S.ti;
    drawTime();
  }

  function play(on) {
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
    if (reduceMotion) return;
    for (const p of $$('g.pipe', S.svg)) {
      const f = p.dataset.var;
      const line = $('.flowline', p);
      const arr = S.run.v[f];
      if (!line || !arr) continue;
      const v = arr[S.ti] || 0;
      const r = Math.abs(v) / (S.flowMax[f] || 1);
      S.dash[f] = ((S.dash[f] || 0) - Math.sign(v) * dt * (10 + 60 * r)) % 1300;
      line.style.strokeDashoffset = S.dash[f].toFixed(1);
    }
  }

  // ---------------------------------------------------------------- tooltips
  function showTipAt(x, y, html) {
    const tip = $('#tip');
    tip.innerHTML = html;
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    const left = x + 16 + r.width > window.innerWidth ? x - 16 - r.width : x + 16;
    const top = y + 16 + r.height > window.innerHeight ? y - 16 - r.height : y + 16;
    tip.style.left = `${Math.max(4, left)}px`;
    tip.style.top = `${Math.max(4, top)}px`;
  }
  function hideTip() {
    $('#tip').hidden = true;
  }

  function nodeTip(e, name) {
    const el = S.st.elements[name];
    if (!el) return hideTip();
    const arr = S.run.v[name];
    const unit = el.unit ? ` <span class="muted">${esc(el.unit)}</span>` : '';
    let body = '';
    if (arr) {
      body = `<div class="row"><i style="background:${CUR}"></i><span>${esc(ui('current_run'))}</span>${fmt(arr[S.ti])}${unit}</div>`;
      const b = S.st.baseline.v[name];
      if (b && b[S.ti] !== arr[S.ti])
        body += `<div class="row"><i style="background:${BASE}"></i><span>${esc(ui('default_run'))}</span>${fmt(b[S.ti])}</div>`;
    } else if (S.st.constants[name]) {
      body = `<div class="row"><span>${esc(ui('kind_const'))}</span>${fmt(S.params[name])}${unit}</div>`;
    }
    showTipAt(e.clientX, e.clientY, `<b>${esc(el.label)}</b>${body}`);
  }

  // ---------------------------------------------------------------- pointer and keys
  let drag = null;

  function snap(c, v) {
    const k = Math.round((v - c.min) / c.step);
    const out = Math.max(c.min, Math.min(c.max, c.min + k * c.step));
    return Number(out.toPrecision(10));
  }

  function sliderValue(g, x) {
    const c = S.st.constants[g.dataset.var];
    const x0 = +g.dataset.x0;
    const x1 = +g.dataset.x1;
    const frac = Math.max(0, Math.min(1, (x - x0) / (x1 - x0)));
    return snap(c, c.min + frac * (c.max - c.min));
  }

  function setParam(name, v) {
    if (S.params[name] === v) return;
    S.params[name] = v;
    drawSliders();
    scheduleRun();
  }

  function onDown(e) {
    if (e.button !== 0 || !S.svg) return;
    const stage = $('#stage');
    const slider = e.target.closest('g.slider');
    if (slider && S.st.constants[slider.dataset.var]) {
      e.preventDefault();
      drag = { type: 'slider', g: slider, id: e.pointerId };
      stage.setPointerCapture(e.pointerId);
      setParam(slider.dataset.var, sliderValue(slider, svgPoint(e).x));
      $('.knob', slider).focus({ preventScroll: true });
      hideTip();
      return;
    }
    const node = e.target.closest('g.node');
    drag = {
      type: node ? 'node' : 'pan',
      node,
      loopmark: e.target.closest('g.loopmark'),
      pipe: e.target.closest('g.pipe'),
      id: e.pointerId,
      sx: e.clientX,
      sy: e.clientY,
      p0: svgPoint(e),
      moved: false,
      view: { ...S.view },
      dx: 0,
      dy: 0,
    };
    stage.setPointerCapture(e.pointerId);
  }

  function onMove(e) {
    if (!drag) return onHover(e);
    if (e.pointerId !== drag.id) return;
    if (drag.type === 'slider') {
      setParam(drag.g.dataset.var, sliderValue(drag.g, svgPoint(e).x));
      return;
    }
    const dx = e.clientX - drag.sx;
    const dy = e.clientY - drag.sy;
    if (!drag.moved && Math.hypot(dx, dy) < 4) return;
    drag.moved = true;
    hideTip();
    if (drag.type === 'pan') {
      S.userView = true;
      $('#stage').classList.add('panning');
      setView({ x: drag.view.x - dx / S.ppu, y: drag.view.y - dy / S.ppu, w: drag.view.w, h: drag.view.h });
    } else {
      const p = svgPoint(e);
      drag.dx = p.x - drag.p0.x;
      drag.dy = p.y - drag.p0.y;
      drag.node.setAttribute('transform', `translate(${drag.dx.toFixed(1)},${drag.dy.toFixed(1)})`);
      drag.node.classList.add('dragging');
    }
  }

  function onUp(e) {
    if (!drag || e.pointerId !== drag.id) return;
    const d = drag;
    drag = null;
    $('#stage').classList.remove('panning');
    if (d.type === 'slider') return;
    if (!d.moved) {
      if (d.loopmark) toggleLoop(d.loopmark.dataset.loop);
      else if (d.node) select(d.node.dataset.var === S.sel ? null : d.node.dataset.var);
      else if (d.pipe) select(d.pipe.dataset.var);
      else {
        select(null);
        if (S.stickyLoop) toggleLoop(S.stickyLoop);
      }
      return;
    }
    if (d.type === 'node') {
      const name = d.node.dataset.var;
      const pos = S.st.positions[name];
      if (pos) moveNode(name, [pos[0] + d.dx, pos[1] + d.dy]);
    }
  }

  async function moveNode(name, xy) {
    try {
      const out = await api('api/layout', { positions: { [name]: xy }, lang: S.lang });
      S.st.svg = out.svg;
      S.st.positions = out.positions;
      mount(out.svg, false);
    } catch (err) {
      toast(err.message);
      mount(S.st.svg, false);
    }
  }

  function onHover(e) {
    const target = e.target.closest ? e.target.closest('g.node, g.pipe, g.loopmark') : null;
    let name = null;
    if (target && !target.classList.contains('loopmark')) name = target.dataset.var;
    if (name !== S.hover) {
      S.hover = name;
      for (const l of $$('g.link', S.svg)) {
        l.classList.toggle('in', !!name && l.dataset.dst === name);
        l.classList.toggle('out', !!name && l.dataset.src === name);
      }
    }
    const loop = target && target.classList.contains('loopmark') ? target.dataset.loop : null;
    if (!S.stickyLoop) showLoop(loop);
    if (name && !e.target.closest('g.slider')) nodeTip(e, name);
    else hideTip();
  }

  function onKnobKey(e) {
    const g = e.target.closest('g.slider');
    const name = g.dataset.var;
    const c = S.st.constants[name];
    let v = S.params[name];
    switch (e.key) {
      case 'ArrowRight':
      case 'ArrowUp':
        v += c.step;
        break;
      case 'ArrowLeft':
      case 'ArrowDown':
        v -= c.step;
        break;
      case 'PageUp':
        v += 10 * c.step;
        break;
      case 'PageDown':
        v -= 10 * c.step;
        break;
      case 'Home':
        v = c.min;
        break;
      case 'End':
        v = c.max;
        break;
      case 'Escape':
      case 'Backspace':
      case 'Delete':
        v = c.value;
        setParam(name, v);
        e.preventDefault();
        return;
      default:
        return;
    }
    e.preventDefault();
    setParam(name, snap(c, v));
  }

  function bind() {
    const stage = $('#stage');
    stage.addEventListener('pointerdown', onDown);
    stage.addEventListener('pointermove', onMove);
    stage.addEventListener('pointerup', onUp);
    stage.addEventListener('pointercancel', onUp);
    stage.addEventListener('pointerleave', () => {
      if (!drag) {
        hideTip();
        if (!S.stickyLoop) showLoop(null);
      }
    });
    stage.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        if (e.ctrlKey || e.metaKey) zoomAt(e.clientX, e.clientY, Math.exp(-e.deltaY * 0.01));
        else {
          S.userView = true;
          setView({ x: S.view.x + e.deltaX / S.ppu, y: S.view.y + e.deltaY / S.ppu, w: S.view.w, h: S.view.h });
        }
      },
      { passive: false },
    );
    stage.addEventListener('dblclick', (e) => {
      const slider = e.target.closest('g.slider');
      if (slider && S.st.constants[slider.dataset.var]) setParam(slider.dataset.var, S.st.constants[slider.dataset.var].value);
      else if (!e.target.closest('g.node')) fitView();
    });
    stage.addEventListener('keydown', (e) => {
      if (e.target.classList && e.target.classList.contains('knob')) onKnobKey(e);
    });
    new ResizeObserver(() => {
      if (!S.svg || !S.view) return;
      if (!S.userView) {
        fitView();
        if (S.run) drawPanel(), drawTime();
        return;
      }
      const r = stage.getBoundingClientRect();
      const cx = S.view.x + S.view.w / 2;
      const cy = S.view.y + S.view.h / 2;
      const w = r.width / S.ppu;
      const h = r.height / S.ppu;
      if (w > 0 && h > 0) setView({ x: cx - w / 2, y: cy - h / 2, w, h });
      if (S.sel || S.run) drawPanel(), drawTime();
    }).observe(stage);

    $('#zoom-in').addEventListener('click', () => {
      const r = stage.getBoundingClientRect();
      zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1.25);
    });
    $('#zoom-out').addEventListener('click', () => {
      const r = stage.getBoundingClientRect();
      zoomAt(r.left + r.width / 2, r.top + r.height / 2, 0.8);
    });
    $('#fit').addEventListener('click', fitView);
    $('#save-layout').addEventListener('click', async () => {
      try {
        const out = await api('api/layout', { positions: {}, save: true, lang: S.lang });
        toast(ui('saved').replace('{path}', out.saved));
      } catch (err) {
        toast(err.message);
      }
    });
    $('#play').addEventListener('click', () => play());
    $('#time').addEventListener('input', (e) => setTime(+e.target.value));
    $('#speed').addEventListener('change', (e) => (S.speed = +e.target.value));
    $('#experiments').addEventListener('change', (e) => applyExperiment(e.target.value));
    $('#reset').addEventListener('click', () => applyExperiment(''));
    $('#pin').addEventListener('click', pinRun);
    $('#lang').addEventListener('click', () => load(S.lang === 'ko' ? 'en' : 'ko').catch((err) => toast(err.message)));
    $('#runs').addEventListener('click', (e) => {
      const b = e.target.closest('[data-unpin]');
      if (!b) return;
      if (b.dataset.unpin === 'all') S.pins = [];
      else S.pins.splice(+b.dataset.unpin, 1);
      drawRuns();
      drawPanel();
      drawTime();
    });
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
    document.addEventListener('keydown', (e) => {
      const t = e.target;
      if (t.closest && (t.closest('input, select, textarea, button') || t.classList.contains('knob'))) return;
      if (e.key === ' ') {
        e.preventDefault();
        play();
      } else if (e.key === 'Escape') {
        select(null);
        if (S.stickyLoop) toggleLoop(S.stickyLoop);
      } else if (e.key === 'f') fitView();
      else if (e.key === 'ArrowRight') setTime(S.ti + 1);
      else if (e.key === 'ArrowLeft') setTime(S.ti - 1);
    });
  }

  function applyExperiment(id) {
    S.exp = id;
    $('#experiments').value = id;
    const x = S.st.experiments.find((e) => e.id === id);
    for (const [n, c] of Object.entries(S.st.constants)) S.params[n] = c.value;
    if (x) Object.assign(S.params, x.params);
    drawSliders();
    banner();
    scheduleRun();
    if (x && x.watch.length) select(x.watch[0]);
  }

  function pinRun() {
    if (S.pins.length >= PIN_COLORS.length) S.pins.shift();
    const used = new Set(S.pins.map((p) => p.color));
    const color = PIN_COLORS.find((c) => !used.has(c));
    S.pins.push({ color, params: changedParams(), run: S.run });
    drawRuns();
    drawPanel();
    drawTime();
  }

  // a small handle for tests and for poking at the page from the console
  window.moniacStudio = { state: S, setParam, select, setTime, play, applyExperiment, pinRun, fitView, toggleLoop };

  // ?lang=en&exp=rate_hike&sel=debt&t=0.6&loop=R1 opens the page in that state
  const query = new URLSearchParams(window.location.search);
  bind();
  load(query.get('lang') || S.lang)
    .then(() => {
      if (query.get('exp')) applyExperiment(query.get('exp'));
      if (query.get('sel')) select(query.get('sel'));
      if (query.get('loop')) toggleLoop(query.get('loop'));
      const t = parseFloat(query.get('t'));
      if (Number.isFinite(t)) {
        const go = () => setTime(Math.round(Math.max(0, Math.min(1, t)) * (S.run.t.length - 1)));
        if (S.busy) setTimeout(go, 300);
        else go();
      }
    })
    .catch((err) => {
      $('#loading').textContent = err.message;
    });
})();
