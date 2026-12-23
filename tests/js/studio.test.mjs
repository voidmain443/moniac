// The pure functions of the studio page (src/moniac/viz/studio_static), run with
// `node --test tests/js/`; tests/test_studio.py runs this file when node is installed.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { snap } from '../../src/moniac/viz/studio_static/canvas.js';
import { niceTicks, pathOf } from '../../src/moniac/viz/studio_static/chart.js';
import { esc, fmt, pct, table, tables } from '../../src/moniac/viz/studio_static/format.js';
import { S, changedParams, paramLabel } from '../../src/moniac/viz/studio_static/page.js';

test('fmt shows four significant digits, thousands separators and a dash for no value', () => {
  assert.equal(fmt(0), '0');
  assert.equal(fmt(3.14159), '3.142');
  assert.equal(fmt(-0.25), '-0.25');
  assert.equal(fmt(120), '120');
  assert.equal(fmt(1234.5), '1,235');
  assert.equal(fmt(9999999), '9,999,999');
  assert.equal(fmt(12345678), '1.23e7');
  assert.equal(fmt(0.0005), '5.00e-4');
  for (const v of [null, undefined, NaN, Infinity]) assert.equal(fmt(v), '–');
});

test('pct compares a value with the default run and stays silent on a small difference', () => {
  assert.equal(pct(110, 100), '+10.0%');
  assert.equal(pct(90, 100), '-10.0%');
  assert.equal(pct(300, 100), '+200%');
  assert.equal(pct(5, -10), '+150%');
  assert.equal(pct(100.01, 100), '');
  assert.equal(pct(1, 0), '');
  assert.equal(pct(null, 1), '');
  assert.equal(pct(1, NaN), '');
});

test('esc escapes the characters that would end text or an attribute', () => {
  assert.equal(esc(`<a href="x">K&L's</a>`), '&lt;a href=&quot;x&quot;&gt;K&amp;L&#39;s&lt;/a&gt;');
  assert.equal(esc(12), '12');
});

test('niceTicks picks round steps inside the range', () => {
  assert.deepEqual(niceTicks(0, 10, 4), [0, 2.5, 5, 7.5, 10]);
  assert.deepEqual(niceTicks(0, 100, 5), [0, 20, 40, 60, 80, 100]);
  assert.deepEqual(niceTicks(0.1, 0.9, 4), [0.2, 0.4, 0.6, 0.8]);
  assert.deepEqual(niceTicks(-5, 5, 4), [-5, -2.5, 0, 2.5, 5]);
  assert.deepEqual(niceTicks(3, 3, 4), [3]);
  for (const [lo, hi, n] of [[0, 1, 4], [12, 3456, 5], [-0.003, 0.002, 4]]) {
    const ticks = niceTicks(lo, hi, n);
    assert.ok(ticks.length >= 2 && ticks.length <= n + 1, `${ticks}`);
    assert.ok(ticks[0] >= lo && ticks[ticks.length - 1] <= hi, `${ticks}`);
  }
});

test('snap moves a slider to a step of its range', () => {
  const c = { min: 0, max: 1, step: 0.1 };
  assert.equal(snap(c, 0.34), 0.3);
  assert.equal(snap(c, 0.7), 0.7);
  assert.equal(snap(c, 0.96), 1);
  assert.equal(snap(c, 7), 1);
  assert.equal(snap(c, -2), 0);
  assert.equal(snap({ min: 5, max: 50, step: 2.5 }, 11), 10);
  assert.equal(snap({ min: -1, max: 1, step: 0.25 }, -0.3), -0.25);
});

test('pathOf draws a series, lifts the pen over a gap and keeps the last point when thinning', () => {
  const X = (t) => t * 10;
  const Y = (v) => 100 - v;
  assert.equal(pathOf([0, 1, 2], [1, 2, 4], X, Y), 'M0.0,99.0L10.0,98.0L20.0,96.0');
  assert.equal(pathOf([0, 1, 2, 3], [1, null, 4, NaN], X, Y), 'M0.0,99.0M20.0,96.0');
  assert.equal(pathOf([], [], X, Y), '');
  const times = Array.from({ length: 11 }, (_, i) => i);
  const d = pathOf(times, times, X, Y, 4);
  assert.deepEqual(
    d.match(/[ML][\d.]+/g).map((p) => parseFloat(p.slice(1))),
    [0, 30, 60, 90, 100],
  );
});


const ODD = ['valueOf', 'toString', 'constructor', '__proto__', 'hasOwnProperty'];

test('a map of the page has only the names that were put into it', () => {
  const empty = table();
  const data = tables(JSON.parse('{"v": {"a": [1]}, "list": [{"b": {}}], "none": null}'));
  for (const name of ODD) {
    for (const map of [empty, data, data.v, data.list[0], data.list[0].b]) assert.equal(map[name], undefined);
    empty[name] = 3;
    assert.equal(empty[name], 3);
  }
  assert.deepEqual(Object.keys(empty), ODD);
  assert.deepEqual(data.v.a, [1]);
});

test('constants called valueOf or __proto__ are constants like any other', () => {
  const entries = ODD.map((n) => `"${n}": {"value": 1, "label": "the ${n}"}`).join(',');
  const map = `{${entries}}`;
  S.st = tables(JSON.parse(`{"ui": {}, "constants": ${map}, "elements": ${map}}`));
  S.params = table();
  for (const [n, c] of Object.entries(S.st.constants)) S.params[n] = c.value;
  assert.deepEqual(Object.keys(changedParams()), []);
  S.params.__proto__ = 2;
  S.params.valueOf = 5;
  const changed = changedParams();
  assert.deepEqual(Object.keys(changed), ['valueOf', '__proto__']);
  assert.equal(JSON.stringify(changed), '{"valueOf":5,"__proto__":2}');
  assert.equal(paramLabel(changed), 'the valueOf 5 · the __proto__ 2');
});
