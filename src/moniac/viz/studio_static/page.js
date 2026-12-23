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
  params: table(), // constant -> value now
  run: null, // {t, v}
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

export function changedParams() {
  const out = table();
  for (const [n, c] of Object.entries(S.st.constants)) if (S.params[n] !== c.value) out[n] = S.params[n];
  return out;
}

export function paramLabel(params) {
  const parts = Object.entries(params).map(([n, v]) => `${S.st.elements[n] ? S.st.elements[n].label : n} ${fmt(v)}`);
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
