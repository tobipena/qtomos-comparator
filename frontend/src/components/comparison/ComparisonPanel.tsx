import { useCallback, useEffect, useState } from 'react';
import { getExecution, type Execution } from '../../api/executions';
import { BASES, compatibility, measurementRows } from '../../domain/comparison';
import { useAsyncResource } from '../../hooks/useAsyncResource';
import Button from '../ui/Button';
import Field from '../ui/Field';
import Notice from '../ui/Notice';
import MeasurementChart from './MeasurementChart';
import MeasurementTable from './MeasurementTable';

type PairProps = { token: string; ids: [string, string]; onUnauthorized: () => void };
function ComparisonData({ token, ids, onUnauthorized }: PairProps) {
  const [basis, setBasis] = useState('ZZZ');
  const [first, second] = ids;
  const load = useCallback((signal: AbortSignal) => Promise.all([getExecution(token, first, signal), getExecution(token, second, signal)]), [token, first, second]);
  const { resource, refresh } = useAsyncResource(load);
  useEffect(() => { if (resource.state === 'error' && resource.error.status === 401) onUnauthorized(); }, [resource, onUnauthorized]);
  if (resource.state === 'loading') return <Notice>Recuperando las mediciones de ambas ejecuciones…</Notice>;
  if (resource.state === 'error') return <><Notice kind="error">No se pudo cargar la comparación. {resource.error.message}</Notice><Button onClick={refresh} variant="secondary">Reintentar comparación</Button></>;
  const [a, b] = resource.data;
  const reasons = compatibility(a, b);
  const rows = measurementRows(a, b, basis);
  return <>
    <div className="comparison-controls"><Field id="comparison-basis" label="Base de medición"><select id="comparison-basis" value={basis} onChange={event => setBasis(event.target.value)}>{BASES.map(value => <option key={value} value={value}>{value}</option>)}</select></Field><p>Escala: valores registrados, sin normalización por shots.</p></div>
    <p className="comparison-context">Convención declarada: A {a.normalized.endian || 'desconocida'} / B {b.normalized.endian || 'desconocida'}. Tres qubits por ejecución.</p>
    {reasons.length > 0 ? <>
      <Notice kind="error"><strong>Comparación conjunta no habilitada.</strong><ul>{reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>Podés consultar los valores por separado.</Notice>
      <div className="separate-measurements"><MeasurementTable rows={rows} basis={basis} only="a" /><MeasurementTable rows={rows} basis={basis} only="b" /></div>
    </> : <><MeasurementChart rows={rows} basis={basis} /><MeasurementTable rows={rows} basis={basis} /></>}
    <p className="hint">* Cero expandido según las reglas del simulador; no estaba escrito en el archivo original. Los originales se conservan intactos.</p>
    {(a.warnings.length > 0 || b.warnings.length > 0) && <details className="validation-observations"><summary>Observaciones de validación ({a.warnings.length + b.warnings.length})</summary>{[a, b].map((execution, index) => <ul key={execution.id}>{execution.warnings.map((warning, position) => <li key={position}>{index === 0 ? 'A' : 'B'} · {warning.path}: {warning.message}</li>)}</ul>)}</details>}
  </>;
}

export default function ComparisonPanel({ selected, token, onRemove, onUnauthorized }: { selected: Execution[]; token: string; onRemove: (id: string) => void; onUnauthorized: () => void }) {
  return <section className="panel comparison-panel" aria-labelledby="comparison-title">
    <p className="eyebrow">COMPARACIÓN DESCRIPTIVA</p><h2 id="comparison-title">Comparar dos ejecuciones</h2>
    <p className="section-description">Seleccioná dos ejecuciones del listado para comparar sus mediciones. Este gráfico no calcula fidelidad ni demuestra calidad del estado o identidad física de los circuitos.</p>
    <p role="status" className="selection-count">{selected.length} de 2 ejecuciones seleccionadas</p>
    <div className="comparison-selection">{selected.map((execution, index) => <div className={`selection-card series-${index === 0 ? 'a' : 'b'}`} key={execution.id}>
      <strong>{index === 0 ? 'A' : 'B'} · {execution.display_name}</strong>
      <span>Circuito: {execution.circuit_label} · modo: {execution.mode || 'desconocido'}</span>
      <span className="identifier">ID: {execution.id}</span>
      {execution.description && <p className="execution-description">{execution.description}</p>}
      <Button variant="secondary" aria-label={`Quitar ${execution.display_name} de la comparación`} onClick={() => onRemove(execution.id)}>Quitar</Button>
    </div>)}</div>
    {selected.length < 2 ? <Notice>Marcá «Comparar» en el listado. Podés elegir ejecuciones de páginas diferentes.</Notice> : <ComparisonData key={selected.map(item => item.id).join(':')} token={token} ids={[selected[0].id, selected[1].id]} onUnauthorized={onUnauthorized} />}
  </section>;
}
