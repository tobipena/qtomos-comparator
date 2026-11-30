import { useId } from 'react';
import { barHeight, chartMaximum, type ComparisonRow } from '../../domain/comparison';

type Props = { rows: ComparisonRow[]; basis: string };
export default function MeasurementChart({ rows, basis }: Props) {
  const id = useId();
  const maximum = chartMaximum(rows);
  const plot = { left: 70, top: 36, width: 700, height: 240 };
  const bottom = plot.top + plot.height;
  const group = plot.width / rows.length;
  return (
    <div className="chart-scroll" tabIndex={0} role="region" aria-label="Gráfico de mediciones; desplazamiento horizontal disponible en pantallas pequeñas">
      <svg className="measurement-chart" viewBox="0 0 800 330" role="img" aria-labelledby={`${id}-title ${id}-description`}>
        <title id={`${id}-title`}>Comparación de mediciones en la base {basis}</title>
        <desc id={`${id}-description`}>Ocho resultados de 000 a 111, con dos barras por resultado. A es azul y B naranja con rayas. Los valores exactos están en la tabla siguiente.</desc>
        <defs><pattern id={`${id}-stripes`} width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#b65316" /><path d="M0 0L6 6" stroke="#fff" strokeOpacity=".35" strokeWidth="1.5" /></pattern></defs>
        <text x={plot.left} y={18} className="chart-label">Valor registrado (sin normalizar)</text>
        {[0, 0.25, 0.5, 0.75, 1].map(fraction => {
          const y = bottom - fraction * plot.height;
          return <g key={fraction}><line x1={plot.left} x2={plot.left + plot.width} y1={y} y2={y} className="chart-grid" /><text x={plot.left - 10} y={y + 4} textAnchor="end" className="chart-tick">{(maximum * fraction).toLocaleString('es-AR', { maximumSignificantDigits: 4 })}</text></g>;
        })}
        {rows.map((row, index) => {
          const x = plot.left + index * group + group / 2;
          return <g key={row.outcome}>
            {(['a', 'b'] as const).map((series, offset) => {
              const height = barHeight(row[series], maximum, plot.height);
              return <rect key={series} data-outcome={row.outcome} data-series={series} data-value={row[series]} x={x - 29 + offset * 31} y={bottom - height} width="25" height={height} fill={series === 'a' ? '#224f80' : `url(#${id}-stripes)`}><title>{series.toUpperCase()} · {row.outcome}: {row[series]}</title></rect>;
            })}
            <text x={x} y={bottom + 24} textAnchor="middle" className="chart-outcome">{row.outcome}</text>
          </g>;
        })}
        <text x={plot.left + plot.width / 2} y="324" textAnchor="middle" className="chart-label">Resultado de tres bits</text>
      </svg>
    </div>
  );
}
