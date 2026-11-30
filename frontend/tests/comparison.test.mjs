import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BASES, OUTCOMES, compatibility, measurementRows, chartMaximum, barHeight } from '../src/domain/comparison.ts';

const fixture = name => JSON.parse(readFileSync(new URL(`../../backend/tests/fixtures/${name}`, import.meta.url), 'utf8'));
const historical = fixture('ghz-historico.json');
const sim = fixture('ghz-sim-run_1.json');
function source(document, id) {
  const expanded_zeros = {};
  const measurements = {};
  for (const basis of BASES) {
    const original = document.measurements[basis].counts ?? document.measurements[basis];
    const omitted = OUTCOMES.filter(key => !(key in original));
    if (omitted.length) expanded_zeros[basis] = omitted;
    measurements[basis] = { counts: Object.fromEntries(OUTCOMES.map(key => [key, original[key] ?? 0])) };
  }
  return { id, normalized: { qubits: document.metadata.qubits, circuit_label: document.metadata.state ?? document.metadata.circuit_name, endian: document.metadata.endian, measurements }, expanded_zeros };
}
const a = source(historical, 'historical');
const b = source(sim, 'sim');

test('ZZZ conserva los valores conocidos de ambos archivos, con orden 000..111', () => {
  const rows = measurementRows(a, b, 'ZZZ');
  assert.deepEqual(rows.map(row => row.outcome), ['000','001','010','011','100','101','110','111']);
  assert.equal(rows[0].a, 353); assert.equal(rows[7].a, 377);
  assert.deepEqual(rows.map(row => row.b), [512,0,0,0,0,0,0,512]);
});
test('las 27 bases y 216 valores por ejecución coinciden con los originales', () => {
  assert.equal(BASES.length, 27); assert.equal(new Set(BASES).size, 27);
  for (const basis of BASES) {
    for (const row of measurementRows(a, b, basis)) {
      assert.equal(row.a, historical.measurements[basis][row.outcome]);
      assert.equal(row.b, sim.measurements[basis].counts[row.outcome] ?? 0);
    }
  }
});
test('cambiar ZZZ por XXX cambia los valores; no es un gráfico fijo', () => {
  const rows = measurementRows(a, b, 'XXX');
  assert.equal(rows[0].a, 201); assert.equal(rows[0].b, 256);
  assert.notDeepEqual(rows, measurementRows(a, b, 'ZZZ'));
});
test('marca solo los 46 ceros expandidos de sim', () => {
  const rows = BASES.flatMap(basis => measurementRows(a, b, basis));
  assert.equal(rows.filter(row => row.expandedB).length, 46);
  assert.equal(rows.filter(row => row.expandedA).length, 0);
  assert.ok(rows.filter(row => row.expandedB).every(row => row.b === 0));
});
test('permite el alias explícito Ghz/ghz y etiquetas exactamente iguales', () => {
  assert.deepEqual(compatibility(a, b), []);
  const same = structuredClone(b);same.normalized.circuit_label = 'Ghz';
  assert.deepEqual(compatibility(a, same), []);
});
test('bloquea nombres parecidos no acordados y circuitos distintos', () => {
  for (const label of ['GHZ', 'ghz-new', ' ghz ', 'bell', '']) {
    const changed = structuredClone(b); changed.normalized.circuit_label = label;
    assert.ok(compatibility(a, changed).length > 0);
  }
});
test('bloquea convenciones distintas o desconocidas sin reordenar bits', () => {
  for (const endian of ['little', '', 'unknown']) {
    const changed = structuredClone(b);changed.normalized.endian = endian;
    assert.ok(compatibility(a, changed).length > 0);
  }
});
test('bloquea mismo id y cantidad incompatible de qubits', () => {
  assert.ok(compatibility(a, a).length > 0);
  const changed = structuredClone(b);changed.normalized.qubits = 2;
  assert.ok(compatibility(a, changed).length > 0);
});
test('no inventa ceros cuando falta un valor del detalle normalizado', () => {
  const changed = structuredClone(b);delete changed.normalized.measurements.ZZZ.counts['001'];
  assert.throws(() => measurementRows(a, changed, 'ZZZ'));
  assert.throws(() => measurementRows(a, b, 'ZZQ'));
});
test('conserva decimales y rechaza valores negativos o no finitos', () => {
  const changed = structuredClone(b);changed.normalized.measurements.ZZZ.counts['000'] = 0.125;
  assert.equal(measurementRows(a, changed, 'ZZZ')[0].b, 0.125);
  for (const invalid of [-1, NaN, Infinity]) {
    changed.normalized.measurements.ZZZ.counts['000'] = invalid;
    assert.throws(() => measurementRows(a, changed, 'ZZZ'));
  }
});
test('altura lineal con misma escala; cero es cero y los valores grandes no desbordan', () => {
  const rows = measurementRows(a, b, 'ZZZ');const maximum = chartMaximum(rows);
  assert.equal(maximum, 512);assert.equal(barHeight(512, maximum, 240), 240);
  assert.equal(barHeight(256, maximum, 240), 120);assert.equal(barHeight(0, maximum, 240), 0);
  assert.equal(barHeight(1e308, 1e308, 240), 240);
});
test('consultar y cambiar bases no modifica los datos recuperados', () => {
  const before = JSON.stringify([a,b]);
  for (const basis of BASES) measurementRows(a,b,basis);
  compatibility(a,b);assert.equal(JSON.stringify([a,b]), before);
});
