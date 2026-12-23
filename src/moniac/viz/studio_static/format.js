/* moniac studio · numbers and text as the page shows them. Pure functions. */

// A map from names of a model to values. It has no members of its own, so a variable that
// is called valueOf, constructor or __proto__ is a name like any other: {}['valueOf'] is a
// function, and {}['__proto__'] = 1 sets nothing.
export const table = () => Object.create(null);

// ``data`` as JSON.parse gives it, with every object in it a map without members.
export function tables(data) {
  const todo = [data];
  while (todo.length) {
    const x = todo.pop();
    if (x === null || typeof x !== 'object') continue;
    todo.push(...Object.values(x).filter((v) => v !== null && typeof v === 'object'));
    if (!Array.isArray(x)) Object.setPrototypeOf(x, null);
  }
  return data;
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export function fmt(v) {
  if (v === null || v === undefined || !Number.isFinite(v)) return '–';
  const a = Math.abs(v);
  if (a >= 1e7 || (a > 0 && a < 1e-3)) return v.toExponential(2).replace('e+', 'e');
  if (a >= 1000) return Math.round(v).toLocaleString('en-US');
  return String(Number(v.toPrecision(4)));
}

export function pct(v, b) {
  if (v === null || b === null || !Number.isFinite(v) || !Number.isFinite(b) || Math.abs(b) < 1e-12) return '';
  const p = ((v - b) / Math.abs(b)) * 100;
  if (Math.abs(p) < 0.05) return '';
  return `${p > 0 ? '+' : ''}${Math.abs(p) >= 100 ? p.toFixed(0) : p.toFixed(1)}%`;
}
