/* moniac studio · the diagram: mounting the SVG, pan and zoom, the sliders under the
   constants, dragging a variable, a closed module or an open one to a new place, opening
   and closing modules and saving the layout. */
import { api } from './api.js';
import { dimsOf, keysOf, lines } from './dims.js';
import { esc, fmt } from './format.js';
import { $, $$, BASE, CUR, S, baseName, hideTip, hooks, showTipAt, toast, ui } from './page.js';
import { drawPanel, select, showLoop, toggleLoop } from './panel.js';
import { drawTime } from './player.js';
import { afterRun, setParam } from './run.js';

// ---------------------------------------------------------------- diagram
export function mount(svgText, fit) {
  const stage = $('#stage');
  stage.innerHTML = svgText;
  const svg = stage.querySelector('svg');
  svg.removeAttribute('width');
  svg.removeAttribute('height');
  svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
  S.svg = svg;
  const vb = svg.viewBox.baseVal;
  S.home = { x: vb.x, y: vb.y, w: vb.width, h: vb.height };
  for (const t of $$('g.mtoggle', svg)) {
    const md = S.st.modules[t.dataset.toggle];
    const word = t.dataset.open === '1' ? 'close_module' : 'open_module';
    t.setAttribute('aria-label', ui(word).replace('{name}', md ? md.label : t.dataset.toggle));
  }
  if (fit || !S.view) fitView();
  else setView(S.view);
  afterRun();
  select(S.sel, true);
  showLoop(S.stickyLoop);
}

function setView(v) {
  S.view = v;
  S.svg.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
  S.ppu = $('#stage').clientWidth / v.w || 1;
}

export function fitView() {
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

function nodeTip(e, name) {
  const el = S.st.elements[name];
  const md = S.st.modules[name];
  if (!el && md) return showTipAt(e.clientX, e.clientY, `<b>${esc(md.label)}</b><div class="row"><span>${esc(ui('module'))}</span></div>`);
  if (!el) return hideTip();
  const arr = S.run.v[name];
  const unit = el.unit ? ` <span class="muted">${esc(el.unit)}</span>` : '';
  let body = '';
  if (dimsOf(name) && el.kind !== 'const') {
    // the value of each line at the time of the player
    for (const l of lines(name))
      if (S.run.v[l.key])
        body += `<div class="row"><i style="background:${l.color}"></i><span>${esc(l.el)}</span>${fmt(S.run.v[l.key][S.ti])}</div>`;
  } else if (dimsOf(name)) {
    const ks = keysOf(name);
    if (ks.length) {
      const vs = ks.map((k) => S.params[k]);
      const lo = Math.min(...vs);
      const hi = Math.max(...vs);
      body = `<div class="row"><span>${esc(ui('kind_const'))}</span>${lo === hi ? fmt(lo) : `${fmt(lo)} … ${fmt(hi)}`}${unit}</div>`;
    }
  } else if (arr) {
    body = `<div class="row"><i style="background:${CUR}"></i><span>${esc(ui('current_run'))}</span>${fmt(arr[S.ti])}${unit}</div>`;
    const b = S.base.v[name];
    if (b && b.length === arr.length && b[S.ti] !== arr[S.ti])
      body += `<div class="row"><i style="background:${BASE}"></i><span>${esc(baseName())}</span>${fmt(b[S.ti])}</div>`;
  } else if (S.st.constants[name]) {
    body = `<div class="row"><span>${esc(ui('kind_const'))}</span>${fmt(S.params[name])}${unit}</div>`;
  }
  showTipAt(e.clientX, e.clientY, `<b>${esc(el.label)}</b>${body}`);
}

// ---------------------------------------------------------------- pointer and keys
let drag = null;

export function snap(c, v) {
  const k = Math.round((v - c.min) / c.step);
  const out = Math.max(c.min, Math.min(c.max, c.min + k * c.step));
  return Number(out.toPrecision(10));
}

// The constant, or the element of one, that a slider of the diagram sets.
export function keyOf(g) {
  const key = g.dataset.key || (g.dataset.row === undefined ? g.dataset.var : null);
  return key && S.st.constants[key] && S.st.constants[key].step !== null ? key : null;
}

// Whether a press follows the one before on the same thing soon enough and near enough to
// be the second half of a double click. The page cannot wait for the browser's dblclick:
// the stage captures the pointer, so the event names the stage and not the slider.
export function isDouble(prev, next, ms = 400, px = 6) {
  return !!prev && prev.key === next.key && next.t - prev.t <= ms && Math.hypot(next.x - prev.x, next.y - prev.y) <= px;
}

let press = null; // the last press on the diagram: {key, t, x, y}

function sliderValue(g, x) {
  const c = S.st.constants[keyOf(g)];
  const x0 = +g.dataset.x0;
  const x1 = +g.dataset.x1;
  const frac = Math.max(0, Math.min(1, (x - x0) / (x1 - x0)));
  return snap(c, c.min + frac * (c.max - c.min));
}

function onDown(e) {
  if (e.button !== 0 || !S.svg) return;
  const stage = $('#stage');
  const slider = e.target.closest('g.slider');
  const key = slider ? keyOf(slider) : null;
  const toggle = e.target.closest('g.mtoggle');
  const tab = toggle ? null : e.target.closest('g.ftab');
  const node = toggle || tab ? null : e.target.closest('g.node');
  const what = key ? 'slider:' + key : toggle ? 'toggle' : tab ? 'frame:' + tab.dataset.module : node ? 'node:' + node.dataset.var : 'stage';
  const now = { key: what, t: e.timeStamp, x: e.clientX, y: e.clientY };
  const second = isDouble(press, now);
  press = second ? null : now;
  if (key) {
    e.preventDefault();
    stage.setPointerCapture(e.pointerId);
    $('.knob', slider).focus({ preventScroll: true });
    hideTip();
    if (second) {
      // a double click puts the default value back
      drag = null;
      setParam(key, S.st.constants[key].value);
      return;
    }
    drag = { type: 'slider', g: slider, key, id: e.pointerId };
    setParam(key, sliderValue(slider, svgPoint(e).x));
    return;
  }
  if (second && what === 'stage') {
    fitView();
    return;
  }
  const members = tab ? memberNodes(tab.dataset.module) : null;
  drag = {
    type: toggle ? 'toggle' : tab ? 'frame' : node ? 'node' : 'pan',
    node,
    toggle,
    tab,
    members,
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
    setParam(drag.key, sliderValue(drag.g, svgPoint(e).x));
    return;
  }
  if (drag.type === 'toggle') return;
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
    const shift = `translate(${drag.dx.toFixed(1)},${drag.dy.toFixed(1)})`;
    for (const g of drag.type === 'frame' ? [drag.tab.closest('g.frame'), ...drag.members] : [drag.node]) {
      g.setAttribute('transform', shift);
      g.classList.add('dragging');
    }
  }
}

// The nodes of the variables of the module ``path``, at every depth, and of its closed
// modules.
function memberNodes(path) {
  const inner = path + '.';
  return $$('g.node', S.svg).filter((g) => g.dataset.var.startsWith(inner));
}

function onUp(e) {
  if (!drag || e.pointerId !== drag.id) return;
  const d = drag;
  drag = null;
  $('#stage').classList.remove('panning');
  if (d.type === 'slider') return;
  if (d.type === 'toggle') {
    if (!d.moved) hooks.module(d.toggle.dataset.toggle);
    return;
  }
  if (!d.moved) {
    if (d.tab) select(d.tab.dataset.module === S.sel ? null : d.tab.dataset.module);
    else if (d.loopmark) toggleLoop(d.loopmark.dataset.loop);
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
    if (pos) moveNodes({ [name]: [pos[0] + d.dx, pos[1] + d.dy] });
  } else if (d.type === 'frame') {
    // an open module moves with all of its variables, and its closed modules
    const moved = {};
    for (const g of d.members) {
      const pos = S.st.positions[g.dataset.var];
      if (pos) moved[g.dataset.var] = [pos[0] + d.dx, pos[1] + d.dy];
    }
    moveNodes(moved);
  }
}

async function moveNodes(positions) {
  try {
    const out = await api('api/layout', { positions, lang: S.lang, closed: S.closed });
    S.st.svg = out.svg;
    S.st.positions = out.positions;
    mount(out.svg, false);
  } catch (err) {
    toast(err.message);
    mount(S.st.svg, false);
  }
}

function onHover(e) {
  const target = e.target.closest ? e.target.closest('g.mtoggle, g.node, g.pipe, g.loopmark') : null;
  let name = null;
  if (target && !target.classList.contains('loopmark') && !target.classList.contains('mtoggle')) name = target.dataset.var;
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
  const name = keyOf(g);
  if (!name) return;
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

export function bindCanvas() {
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
  stage.addEventListener('keydown', (e) => {
    if (!e.target.classList) return;
    if (e.target.classList.contains('knob')) onKnobKey(e);
    else if (e.target.classList.contains('mtoggle') && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      hooks.module(e.target.dataset.toggle);
    }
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
      const out = await api('api/layout', { positions: {}, save: true, lang: S.lang, closed: S.closed });
      toast(ui('saved').replace('{path}', out.saved));
    } catch (err) {
      toast(err.message);
    }
  });
}
