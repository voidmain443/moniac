/* moniac studio: the page that m.studio() serves. Plain JavaScript modules, no build step,
   no network access beyond the local moniac server that served it.

   api.js     the server                 format.js  numbers and text
   page.js    shared state and words     dims.js    elements of dimensions, colours
   chart.js   line charts                player.js  time
   panel.js   the side panel, selection  run.js     a run drawn into the page
   canvas.js  the diagram                main.js    the header, the keys and the start */
import { api, setting } from './api.js';
import { bindCanvas, fitView, mount } from './canvas.js';
import { focusKey, initDims } from './dims.js';
import { esc } from './format.js';
import { $, BASE, CUR, PIN_COLORS, S, changedParams, hooks, paramLabel, toast, ui } from './page.js';
import { bindPanel, drawPanel, select, toggleLoop } from './panel.js';
import { bindPlayer, drawTime, play, setTime } from './player.js';
import { afterRun, drawSliders, scheduleRun, setParam } from './run.js';

function stateQuery(lang) {
  const q = new URLSearchParams({ lang });
  for (const p of S.closed) q.append('closed', p);
  return 'api/state?' + q.toString();
}

async function load(lang) {
  let st;
  try {
    st = await api(stateQuery(lang));
  } catch (err) {
    if (!S.closed.length) throw err;
    S.closed = []; // a module of the address that the model does not have
    toast(err.message);
    st = await api(stateQuery(lang));
  }
  const first = !S.st;
  S.st = st;
  S.lang = st.lang;
  S.keys = null;
  initDims();
  if (first) {
    for (const [n, c] of Object.entries(st.constants)) S.params[n] = c.value;
    S.run = st.baseline;
    S.base = st.baseline;
    S.baseFor = '';
  }
  document.documentElement.lang = st.lang;
  $('#loading').hidden = true;
  chrome();
  mount(st.svg, first);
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
  $('#c-tag').textContent = ui('changes');
  $('#play').setAttribute('aria-label', ui(S.playing ? 'pause' : 'play'));
  const sel = $('#experiments');
  sel.innerHTML =
    `<option value="">${esc(ui('none'))}</option>` +
    st.experiments
      .map((x) => {
        const q = x.question || x.id || '';
        const short = q.length > 46 ? q.slice(0, 45) + '…' : q;
        return `<option value="${esc(x.id)}" title="${esc(q)}">${esc(short)}</option>`;
      })
      .join('');
  sel.value = S.exp;
  sel.parentElement.hidden = !st.experiments.length;
  banner();
  drawRuns();
}

// The question of the thought experiment shown and everything it changes: what has no
// slider on the page is marked, and its baseline and settings of the run are named.
function banner() {
  const x = S.st.experiments.find((e) => e.id === S.exp);
  $('#banner').hidden = !x;
  if (!x) return;
  $('#question').textContent = x.question || x.id;
  const part = { baseline: ui('part_baseline'), run: ui('part_run') };
  $('#changes').innerHTML = x.changes
    .map(
      (c) =>
        `<span class="change${c.slider ? '' : ' fixed'}">${part[c.part] ? `<em>${esc(part[c.part])}</em> ` : ''}${esc(c.label)} = <b>${esc(
          c.value,
        )}</b>${c.slider ? '' : ` <small>${esc(ui('no_slider'))}</small>`}</span>`,
    )
    .join('');
}

const pinLabel = (p) => (p.exp ? `${p.exp} · ` : '') + paramLabel(p.params);

function drawRuns() {
  const x = S.st.experiments.find((e) => e.id === S.exp);
  const chips = [
    `<span class="chip"><i style="background:${CUR}"></i>${esc(ui('current_run'))}</span>`,
    `<span class="chip"><i style="background:${BASE}"></i>${esc(ui(x && x.own_baseline ? 'exp_baseline' : 'default_run'))}</span>`,
  ];
  S.pins.forEach((p, k) =>
    chips.push(
      `<span class="chip" title="${esc(pinLabel(p))}"><i style="background:${p.color}"></i>${esc(
        pinLabel(p),
      )}<button type="button" data-unpin="${k}" aria-label="×">×</button></span>`,
    ),
  );
  if (S.pins.length > 1)
    chips.push(`<button type="button" class="chip clear" data-unpin="all">${esc(ui('clear_pins'))}</button>`);
  $('#runs').innerHTML = chips.join('');
}

function bind() {
  bindCanvas();
  bindPanel();
  bindPlayer();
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

// Show a thought experiment: its changes on the sliders, the elements it watches among the
// lines, and a run of everything it changes, which the server makes from its id.
function applyExperiment(id) {
  const x = S.st.experiments.find((e) => e.id === id);
  S.exp = x ? id : '';
  $('#experiments').value = S.exp;
  for (const [n, c] of Object.entries(S.st.constants)) S.params[n] = c.value;
  if (x) for (const [k, v] of Object.entries(x.params)) if (S.st.constants[k]) S.params[k] = v;
  if (x) for (const w of x.watch.slice().reverse()) focusKey(w);
  drawSliders();
  banner();
  drawRuns();
  scheduleRun();
  if (x && x.watch.length) select(x.watch[0]);
}

// Open the module ``path`` when the diagram shows it closed, else close it.
async function toggleModule(path) {
  const closed = S.closed.includes(path);
  const before = S.closed;
  S.closed = closed ? S.closed.filter((p) => p !== path) : [...S.closed, path];
  try {
    const out = await api('api/layout', { positions: {}, lang: S.lang, closed: S.closed });
    S.st.svg = out.svg;
    S.st.positions = out.positions;
    mount(out.svg, false);
    if (S.sel === path) drawPanel();
  } catch (err) {
    S.closed = before;
    toast(err.message);
  }
}

function dimsChanged() {
  afterRun();
  if (S.st.series === 'some') scheduleRun(); // the server sends the lines the page draws
}

function pinRun() {
  if (S.pins.length >= PIN_COLORS.length) S.pins.shift();
  const used = new Set(S.pins.map((p) => p.color));
  const color = PIN_COLORS.find((c) => !used.has(c));
  S.pins.push({ color, params: changedParams(), exp: S.exp, run: S.run });
  drawRuns();
  drawPanel();
  drawTime();
}

// a small handle for tests and for poking at the page from the console
window.moniacStudio = { state: S, setParam, select, setTime, play, applyExperiment, pinRun, fitView, toggleLoop, toggleModule };
hooks.dims = dimsChanged;
hooks.param = setParam;
hooks.module = toggleModule;

// ?lang=en&exp=rate_hike&sel=population[capital]&t=0.6&loop=R1&closed=economy opens the
// page in that state
const query = new URLSearchParams(window.location.search);
S.closed = query.getAll('closed').flatMap((c) => c.split(',')).filter(Boolean);
S.lang = setting('lang') || 'en';
S.reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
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
