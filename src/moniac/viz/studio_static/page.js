/* moniac studio · what every part of the page shares: its state, the words of the
   interface, the toast and the tooltip. Nothing here touches the document while loading. */
import { fmt, table } from './format.js';

export const NS = 'http://www.w3.org/2000/svg';
export const CUR = '#257de0';
export const BASE = '#b8bfc8';
export const PIN_COLORS = ['#f47230', '#00b894', '#f2a600', '#ee7fac'];
export const PLAY_SECONDS = 10; // a whole run plays in ten seconds at 1x

export const $ = (sel, el = document) => el.querySelector(sel);
export const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));

export const S = {
  lang: 'en', // main.js sets the language the server chose
  st: null, // /api/state
  params: table(), // constant, or element of one (amenity[capital]) -> value now
  run: null, // {t, v}
  base: null, // the run the current one is compared with: the default run, or an experiment's baseline
  baseFor: '', // the experiment whose baseline S.base is ('' for the default run)
  shown: table(), // dimension -> its shown elements, one for each colour (dims.js)
  at: table(), // dimension -> the element where a variable that draws along another one stands
  along: table(), // variable -> the dimension whose elements are its lines
  index: table(), // dimension -> Map from element to its place
  keys: null, // constant with dimensions -> its keys with sliders (dims.js)
  closed: [], // the modules the diagram shows closed
  find: table(), // dimension or constant -> the text that narrows its list in the panel
  scale: table(), // variable -> [lo, hi] over this run and the default run
  flowMax: table(), // flow -> largest |value| in this run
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
  dash: table(), // flow -> offset of its moving dashes
  svg: null,
  reduceMotion: false, // main.js asks the browser
};

export const ui = (k) => (S.st && S.st.ui[k]) || k;

// What a module that is loaded before another one asks of it: main.js fills these in.
// dims: the shown elements changed; param: a constant changed; module: open or close one.
export const hooks = { dims: () => {}, param: () => {}, module: () => {} };

// The run that the current one is compared with, by name.
export const baseName = () => ui(S.baseFor ? 'exp_baseline' : 'default_run');

export function changedParams() {
  const out = table();
  for (const [n, c] of Object.entries(S.st.constants)) if (S.params[n] !== c.value) out[n] = S.params[n];
  return out;
}

// The label of a variable, or of an element of one: ``Capacity[provinces]``.
export function nameLabel(key) {
  const el = S.st.elements[key];
  if (el) return el.label;
  const i = key.indexOf('[');
  const of = i > 0 ? S.st.elements[key.slice(0, i)] : null;
  return of ? of.label + key.slice(i) : key;
}

export function paramLabel(params) {
  const parts = Object.entries(params).map(([n, v]) => `${nameLabel(n)} ${fmt(v)}`);
  return parts.length ? parts.join(' · ') : ui('default_run');
}

let toastTimer = 0;
export function toast(text, ms = 3600) {
  const el = $('#toast');
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), ms);
}

// ---------------------------------------------------------------- tooltips
export function showTipAt(x, y, html) {
  const tip = $('#tip');
  tip.innerHTML = html;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  const left = x + 16 + r.width > window.innerWidth ? x - 16 - r.width : x + 16;
  const top = y + 16 + r.height > window.innerHeight ? y - 16 - r.height : y + 16;
  tip.style.left = `${Math.max(4, left)}px`;
  tip.style.top = `${Math.max(4, top)}px`;
}
export function hideTip() {
  $('#tip').hidden = true;
}
