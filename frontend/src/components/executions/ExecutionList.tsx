import type { Execution, ExecutionPage } from '../../api/executions';
import type { Resource } from '../../hooks/useAsyncResource';
import Button from '../ui/Button';
import Notice from '../ui/Notice';

const dateFormat = new Intl.DateTimeFormat('es-AR', { dateStyle: 'short', timeStyle: 'short' });
function date(value: string) { const parsed = new Date(value); return Number.isNaN(parsed.valueOf()) ? value : dateFormat.format(parsed); }
function deviceLabel(value: unknown): string { return value == null || value === '' ? 'No declarado' : typeof value === 'string' ? value : JSON.stringify(value); }
type Props = { resource: Resource<ExecutionPage>; refresh: () => void; onPage: (offset: number) => void; selected: Execution[]; onToggle: (execution: Execution) => void };
export default function ExecutionList({ resource, refresh, onPage, selected, onToggle }: Props) {
  return <section className="panel executions-panel" aria-labelledby="list-title" aria-busy={resource.state === 'loading'}>
    <div className="section-heading"><div><p className="eyebrow">COLECCIÓN COMPARTIDA</p><h2 id="list-title">Ejecuciones guardadas</h2></div><Button variant="secondary" onClick={refresh} busy={resource.state === 'loading'}>Actualizar listado</Button></div>
    <p className="section-description">Archivos conservados para volver a consultar sus mediciones. El modo y dispositivo son datos declarados; su origen no está verificado.</p>
    {resource.state === 'loading' && <Notice>Consultando ejecuciones…</Notice>}
    {resource.state === 'error' && <Notice kind="error">No se pudo actualizar el listado. {resource.error.message}</Notice>}
    {resource.state === 'ready' && <>
      <p className="collection-count" role="status">{resource.data.total} {resource.data.total === 1 ? 'ejecución guardada' : 'ejecuciones guardadas'}</p>
      {resource.data.total === 0 ? <div className="empty-state"><h3>Todavía no hay ejecuciones</h3><p>Cargá el primer JSON completo para empezar tu colección.</p></div> : <>
        {resource.data.items.length === 0 ? <Notice>Esta página ya no tiene registros. Volvé a la primera página.</Notice> : <ol className="execution-list" aria-label="Ejecuciones">
          {resource.data.items.map(execution => <li key={execution.id} className="execution-card">
            <div className="execution-heading"><h3>{execution.display_name}</h3><span className="badge">{execution.mode === 'sim' ? 'Simulación' : execution.mode === 'qpu' ? 'QPU declarado' : execution.mode || 'Modo desconocido'}</span></div>
            <p className="filename">{execution.filename} · {(execution.byte_size / 1024).toLocaleString('es-AR', { maximumFractionDigits: 1 })} KiB</p>
            <dl className="execution-facts"><div><dt>Circuito</dt><dd>{execution.circuit_label}</dd></div><div><dt>Dispositivo declarado</dt><dd>{deviceLabel(execution.device)}</dd></div><div><dt>Fecha de carga</dt><dd><time dateTime={execution.uploaded_at}>{date(execution.uploaded_at)}</time></dd></div><div><dt>Adquisición</dt><dd>{execution.acquisition_interval ? `${date(execution.acquisition_interval.start)} – ${date(execution.acquisition_interval.end)}` : 'Desconocida'}</dd></div></dl>
            {execution.description && <p className="execution-description">{execution.description}</p>}
            <p className="identifier">ID: {execution.id}</p>
            <label className="compare-check"><input type="checkbox" checked={selected.some(item => item.id === execution.id)} disabled={selected.length >= 2 && !selected.some(item => item.id === execution.id)} onChange={() => onToggle(execution)} aria-label={`Comparar ${execution.display_name} (${execution.id})`} />Comparar{selected.some(item => item.id === execution.id) ? ` · ${selected[0]?.id === execution.id ? 'A' : 'B'}` : ''}</label>
          </li>)}
        </ol>}
        <nav className="pagination" aria-label="Páginas de ejecuciones"><Button variant="secondary" onClick={() => onPage(Math.max(0, resource.data.offset - resource.data.limit))} disabled={resource.data.offset === 0}>Anterior</Button><span>Página {Math.floor(resource.data.offset / resource.data.limit) + 1} de {Math.max(1, Math.ceil(resource.data.total / resource.data.limit))}</span><Button variant="secondary" onClick={() => onPage(resource.data.offset + resource.data.limit)} disabled={resource.data.offset + resource.data.limit >= resource.data.total}>Siguiente</Button></nav>
        {resource.data.items.length === 0 && <Button variant="secondary" onClick={() => onPage(0)}>Primera página</Button>}
      </>}
    </>}
  </section>;
}
