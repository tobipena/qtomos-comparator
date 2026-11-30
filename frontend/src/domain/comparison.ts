// Reglas puras de comparación descriptiva; no calcula reconstrucción ni fidelidad.
export const BASES = ['X', 'Y', 'Z'].flatMap(a => ['X', 'Y', 'Z'].flatMap(b => ['X', 'Y', 'Z'].map(c => a + b + c)));
export const OUTCOMES = Array.from({ length: 8 }, (_, index) => index.toString(2).padStart(3, '0'));

export type Tomography = {
  qubits: number;
  circuit_label: string;
  endian: string;
  measurements: Record<string, { counts: Record<string, number> }>;
};
export type ComparisonSource = { id: string; normalized: Tomography; expanded_zeros: Record<string, string[]> };
export type ComparisonRow = { outcome: string; a: number; b: number; expandedA: boolean; expandedB: boolean };

function circuitKey(label: string) {
  // Única equivalencia de etiquetas acordada en P01.1. No hacer matching difuso.
  return label === 'Ghz' || label === 'ghz' ? 'ghz' : label;
}

export function compatibility(a: ComparisonSource, b: ComparisonSource): string[] {
  const reasons: string[] = [];
  if (a.id === b.id) reasons.push('Elegí dos ejecuciones distintas.');
  if (a.normalized.qubits !== 3 || b.normalized.qubits !== 3) reasons.push('La comparación requiere tres qubits en ambas ejecuciones.');
  if (!a.normalized.circuit_label.trim() || !b.normalized.circuit_label.trim()) {
    reasons.push('Falta la etiqueta de circuito de alguna ejecución.');
  } else if (circuitKey(a.normalized.circuit_label) !== circuitKey(b.normalized.circuit_label)) {
    reasons.push('Las etiquetas de circuito no son compatibles.');
  }
  const conventions = [a.normalized.endian, b.normalized.endian];
  if (conventions.some(value => !['big', 'little'].includes(value))) reasons.push('Falta una convención de bits conocida en alguna ejecución.');
  else if (conventions[0] !== conventions[1]) reasons.push('Las convenciones de bits son distintas (big/little). No se reordenan automáticamente.');
  return reasons;
}

export function measurementRows(a: ComparisonSource, b: ComparisonSource, basis: string): ComparisonRow[] {
  if (!BASES.includes(basis)) throw new Error('Base de medición desconocida.');
  return OUTCOMES.map(outcome => {
    const values = [a.normalized.measurements[basis]?.counts[outcome], b.normalized.measurements[basis]?.counts[outcome]];
    if (values.some(value => typeof value !== 'number' || !Number.isFinite(value) || value < 0)) {
      throw new Error(`Falta un valor válido para ${basis}/${outcome}.`);
    }
    return { outcome, a: values[0], b: values[1], expandedA: a.expanded_zeros[basis]?.includes(outcome) ?? false, expandedB: b.expanded_zeros[basis]?.includes(outcome) ?? false };
  });
}

export function chartMaximum(rows: ComparisonRow[]): number {
  return Math.max(1, ...rows.flatMap(row => [row.a, row.b]));
}

// Dividir primero evita desbordar al representar conteos muy grandes.
export function barHeight(value: number, maximum: number, height: number): number {
  return value / maximum * height;
}
