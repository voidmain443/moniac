// The pure functions of the studio page (src/moniac/viz/studio_static), run with
// `node --test tests/js/`; tests/test_studio.py runs this file when node is installed.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { isDouble, keyOf, snap } from '../../src/moniac/viz/studio_static/canvas.js';
import { niceTicks, pathOf, placeEnds } from '../../src/moniac/viz/studio_static/chart.js';
import {
  COLORS,
  caption,
  focusKey,
  initDims,
  keysOf,
  lines,
  splitKey,
  toggleShown,
  wanted,
} from '../../src/moniac/viz/studio_static/dims.js';
import { esc, fmt, pct, table, tables } from '../../src/moniac/viz/studio_static/format.js';
import { S, changedParams, nameLabel, paramLabel } from '../../src/moniac/viz/studio_static/page.js';
import { runRequest } from '../../src/moniac/viz/studio_static/run.js';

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

test('a second press on the same slider soon after the first is a double click', () => {
  const first = { key: 'slider:k', t: 1000, x: 50, y: 60 };
  assert.equal(isDouble(null, first), false);
  assert.equal(isDouble(first, { ...first, t: 1300, x: 53 }), true);
  assert.equal(isDouble(first, { ...first, t: 1500 }), false); // too late
  assert.equal(isDouble(first, { ...first, t: 1100, x: 70 }), false); // too far
  assert.equal(isDouble(first, { ...first, key: 'slider:other', t: 1100 }), false);
});

test('a label at the end of a line moves clear of the one above or is left out', () => {
  const placed = placeEnds(
    [
      { y: 50, text: 'a' },
      { y: 54, text: 'b' },
      { y: 56, text: 'b2' }, // would stand too far below its line
      { y: 90, text: 'c' },
      { y: 300, text: 'd' },
      { y: NaN, text: 'e' },
    ],
    0,
    200,
  );
  assert.deepEqual(
    placed.map((p) => [p.text, p.ly]),
    [
      ['a', 50],
      ['b', 61],
      ['c', 90],
    ],
  );
  // of lines that end at one place, the one drawn last is the one the reader sees
  const same = placeEnds([{ y: 40, text: 'first' }, { y: 40, text: 'last' }], 0, 200);
  assert.deepEqual(same.map((p) => p.text), ['last']);
});

function threeDims() {
  S.st = tables({
    ui: {},
    dims: {
      region: { elements: ['north', 'south', 'east', 'west', 'r5', 'r6', 'r7', 'r8', 'r9', 'r10'], size: 10 },
      age: { elements: ['young', 'old'], size: 2 },
    },
    elements: {
      people: { kind: 'stock', label: 'People', dims: ['region', 'age'] },
      cap: { kind: 'const', label: 'Capacity', dims: ['age'] },
      total: { kind: 'aux', label: 'Total' },
    },
    constants: {
      'cap[young]': { value: 1, min: 0, max: 2, step: 0.1, var: 'cap' },
      'cap[old]': { value: 1, min: 0, max: 2, step: 0.1, var: 'cap' },
    },
  });
  S.shown = table();
  S.at = table();
  S.along = table();
  S.keys = null;
  initDims();
}

test('the first elements of a dimension are shown, each in its colour', () => {
  threeDims();
  assert.equal(COLORS.length, 8);
  assert.deepEqual(S.shown.region, ['north', 'south', 'east', 'west', 'r5', 'r6', 'r7', 'r8']);
  const ls = lines('people');
  assert.equal(ls.length, 8);
  assert.deepEqual(ls[0], { key: 'people[north,young]', el: 'north', color: COLORS[0] });
  assert.equal(caption('people'), 'young');
  // the lines run along another dimension at a chosen element of the first
  S.along.people = 'age';
  S.at.region = 'east';
  assert.deepEqual(
    lines('people').map((l) => [l.key, l.color]),
    [
      ['people[east,young]', COLORS[0]],
      ['people[east,old]', COLORS[1]],
    ],
  );
  assert.equal(caption('people'), 'east');
  assert.deepEqual(wanted(), ['people[east,young]', 'people[east,old]']);
});

test('an element keeps its colour, and a new one takes a free colour', () => {
  threeDims();
  assert.equal(toggleShown('region', 'r9'), false); // every colour is taken
  assert.equal(toggleShown('region', 'south'), true);
  assert.equal(S.shown.region.includes('south'), false);
  assert.equal(toggleShown('region', 'r10'), true);
  const ls = lines('people');
  assert.deepEqual(
    ls.map((l) => l.el),
    ['north', 'east', 'west', 'r5', 'r6', 'r7', 'r8', 'r10'],
  );
  assert.equal(ls.find((l) => l.el === 'r10').color, COLORS[1]); // the colour south left
  assert.equal(ls.find((l) => l.el === 'east').color, COLORS[2]); // unchanged
  // one element stays shown
  threeDims();
  for (const e of ['north', 'south', 'east', 'west', 'r5', 'r6', 'r7', 'r8']) toggleShown('region', e);
  assert.deepEqual(lines('people').map((l) => l.el), ['r8']);
});

test('a column of a thought experiment or an address shows its element', () => {
  threeDims();
  assert.deepEqual(splitKey('people[r9,old]'), { name: 'people', elements: ['r9', 'old'] });
  assert.equal(splitKey('people'), null);
  assert.equal(focusKey('people[r9,old]'), 'people');
  assert.equal(S.shown.region.includes('r9'), true);
  assert.equal(S.at.age, 'old');
  assert.equal(focusKey('people[nowhere,old]'), 'people'); // an element it does not know: nothing
  assert.equal(S.shown.region.includes('nowhere'), false);
  assert.equal(focusKey('people[north]'), null);
  assert.equal(focusKey('nobody[north,old]'), null);
});

test('the sliders of a constant with dimensions go by the keys of its elements', () => {
  threeDims();
  assert.deepEqual(keysOf('cap'), ['cap[young]', 'cap[old]']);
  assert.deepEqual(keysOf('people'), []);
  assert.equal(nameLabel('cap[old]'), 'Capacity[old]');
  assert.equal(nameLabel('total'), 'Total');
  assert.equal(nameLabel('nobody[x]'), 'nobody[x]');
  const row = (dataset) => ({ dataset });
  assert.equal(keyOf(row({ var: 'cap', row: '1', key: 'cap[old]' })), 'cap[old]');
  assert.equal(keyOf(row({ var: 'cap', row: '1' })), null); // a row the page has not given a key
  assert.equal(keyOf(row({ var: 'cap' })), null); // the constant has no slider of its own
  assert.equal(keyOf(row({ var: 'cap', row: '0', key: 'cap[nowhere]' })), null);
});

test('a run asks for the baseline it is compared with only when that changes', () => {
  threeDims();
  S.st.series = 'all';
  S.st.experiments = [
    { id: 'own', own_baseline: true },
    { id: 'plain', own_baseline: false },
  ];
  S.params = table();
  for (const [k, c] of Object.entries(S.st.constants)) S.params[k] = c.value;
  S.params['cap[old]'] = 1.5;
  const ask = (exp, baseFor) => {
    S.exp = exp;
    S.baseFor = baseFor;
    return runRequest();
  };
  assert.deepEqual(JSON.parse(JSON.stringify(ask('', ''))), { params: { 'cap[old]': 1.5 } });
  assert.equal(ask('plain', '').exp, 'plain');
  assert.equal(ask('plain', '').base, undefined); // compared with the default run, which it has
  assert.equal(ask('own', '').base, true);
  assert.equal(ask('own', 'own').base, undefined);
  assert.equal(ask('', 'own').base, true); // back to the default run
  // a large model names the columns it draws, and asks for them in both runs
  S.st.series = 'some';
  const body = ask('', '');
  assert.deepEqual(body.series, wanted());
  assert.equal(body.base, true);
});
