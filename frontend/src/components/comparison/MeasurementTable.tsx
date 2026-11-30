import type { ComparisonRow } from '../../domain/comparison';

export default function MeasurementTable({ rows, basis, only }: { rows: ComparisonRow[]; basis: string; only?: 'a' | 'b' }) {
  const series = only ? [only] : ['a', 'b'] as const;
  return <div className="table-scroll"><table className="measurement-table">
    <caption>Valores registrados · base {basis}{only ? ` · ejecución ${only.toUpperCase()}` : ''}</caption>
    <thead><tr><th scope="col">Resultado</th>{series.map(key => <th scope="col" key={key}>Ejecución {key.toUpperCase()}</th>)}</tr></thead>
    <tbody>{rows.map(row => <tr key={row.outcome}><th scope="row">{row.outcome}</th>{series.map(key => <td key={key}>{String(row[key as 'a' | 'b'])}{(key === 'a' ? row.expandedA : row.expandedB) && <abbr title="Cero expandido por el validador; omitido en el archivo original"> *</abbr>}</td>)}</tr>)}</tbody>
  </table></div>;
}
