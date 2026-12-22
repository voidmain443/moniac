/* moniac studio · the diagram: mounting the SVG, pan and zoom, the sliders under the
   constants, dragging a variable to a new place and saving the layout. */
import { api } from './api.js';
import { esc, fmt } from './format.js';
import { $, $$, BASE, CUR, S, hideTip, showTipAt, toast, ui } from './page.js';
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

export function snap(c, v) {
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
}
