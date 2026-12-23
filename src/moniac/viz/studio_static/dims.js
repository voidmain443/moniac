/* moniac studio · the elements of dimensions: which ones the page shows, their colours and
   the lines of a variable with dimensions.

   The reader chooses the elements of each dimension that the page shows, at most one for
   each colour. An element keeps its colour while it is shown, in every chart and slider of
   the page; the first elements of a dimension have the colours in their order. A variable
   over several dimensions draws the shown elements of one of them as lines, at one
   element of each of the others. Nothing is summed: what the model does not compute, the
   page does not show. */
import { table } from './format.js';
import { S } from './page.js';

// the eight colours of moniac's charts (moniac.viz.style.PALETTE), in their order
export const COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];

export function dimsOf(name) {
  const el = S.st && S.st.elements[name];
  return (el && el.dims) || null;
}

// The elements of every dimension shown and where the others stand, kept from before
// where they still fit (after a change of language, for one).
export function initDims() {
  const shown = table();
  const at = table();
  const index = table();
  for (const [d, info] of Object.entries(S.st.dims)) {
    const els = info.elements;
    index[d] = new Map(els.map((e, i) => [e, i]));
    const n = Math.min(COLORS.length, els.length);
    const old = S.shown[d];
    shown[d] = old && old.length === n && old.every((e) => e === null || index[d].has(e)) ? old : els.slice(0, n);
    at[d] = S.at[d] !== undefined && index[d].has(S.at[d]) ? S.at[d] : els[0];
  }
  S.shown = shown;
  S.at = at;
  S.index = index;
}

export function colorOf(dim, element) {
  const k = S.shown[dim] ? S.shown[dim].indexOf(element) : -1;
  return k < 0 ? null : COLORS[k];
}

// The shown elements of ``dim`` in the order of the dimension.
export function shownOf(dim) {
  return S.shown[dim].filter((e) => e !== null).sort((a, b) => S.index[dim].get(a) - S.index[dim].get(b));
}

export function alongOf(name) {
  const dims = dimsOf(name);
  const a = S.along[name];
  return a && dims.includes(a) ? a : dims[0];
}

export const column = (name, elements) => `${name}[${elements.join(',')}]`;

// ``population[seoul,0-14]`` as its variable and its elements; null for a plain name
export function splitKey(key) {
  const i = key.indexOf('[');
  if (i < 1 || !key.endsWith(']')) return null;
  return { name: key.slice(0, i), elements: key.slice(i + 1, -1).split(',') };
}

// The lines of a variable with dimensions: for each shown element of the dimension it
// draws along, its column, the element and its colour.
export function lines(name) {
  const dims = dimsOf(name);
  const along = alongOf(name);
  return shownOf(along).map((e) => ({
    key: column(
      name,
      dims.map((d) => (d === along ? e : S.at[d])),
    ),
    el: e,
    color: colorOf(along, e),
  }));
}

// Where the other dimensions of a line stand: "0-14, male"; empty for one dimension.
export function caption(name) {
  const along = alongOf(name);
  return dimsOf(name)
    .filter((d) => d !== along)
    .map((d) => S.at[d])
    .join(', ');
}

// Show ``element`` of ``dim`` or stop showing it. One element stays; a new one takes a free
// colour. Returns false when every colour is taken.
export function toggleShown(dim, element) {
  const slots = S.shown[dim];
  const k = slots.indexOf(element);
  if (k >= 0) {
    if (slots.filter((e) => e !== null).length > 1) slots[k] = null;
    return true;
  }
  const free = slots.indexOf(null);
  if (free < 0) return false;
  slots[free] = element;
  return true;
}

// Show ``element`` of ``dim``, in the place of the last colour when every one is taken.
export function ensureShown(dim, element) {
  const slots = S.shown[dim];
  if (!S.index[dim] || !S.index[dim].has(element) || slots.includes(element)) return;
  const free = slots.indexOf(null);
  slots[free < 0 ? slots.length - 1 : free] = element;
}

// Make the column ``key`` one of the lines of its variable: its element of the dimension
// the variable draws along is shown, and the others stand at its elements.
export function focusKey(key) {
  const part = splitKey(key);
  const dims = part && dimsOf(part.name);
  if (!dims || dims.length !== part.elements.length) return null;
  const along = alongOf(part.name);
  dims.forEach((d, i) => {
    if (d === along) ensureShown(d, part.elements[i]);
    else if (S.index[d] && S.index[d].has(part.elements[i])) S.at[d] = part.elements[i];
  });
  return part.name;
}

// Whether ``run`` has values of the variable ``name``: of one of its lines for a variable
// with dimensions.
export function hasRun(name, run = S.run) {
  if (!run) return false;
  return dimsOf(name) ? lines(name).some((l) => run.v[l.key]) : !!run.v[name];
}

// The text of the elements of a key: ``capital, 0-14`` for ``capacity[capital,0-14]``.
export function keyText(key) {
  const part = splitKey(key);
  return part ? part.elements.join(', ') : key;
}

// The columns that the page draws: the lines of every variable of a run that has dimensions.
export function wanted() {
  const out = [];
  for (const [name, el] of Object.entries(S.st.elements))
    if (el.dims && el.kind !== 'const') for (const l of lines(name)) out.push(l.key);
  return out;
}

// The keys of the constant ``name`` that have sliders, in the order of its values.
export function keysOf(name) {
  if (!S.keys) {
    S.keys = table();
    for (const [k, c] of Object.entries(S.st.constants)) if (c.var !== undefined) (S.keys[c.var] ||= []).push(k);
  }
  return S.keys[name] || [];
}
