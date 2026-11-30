import ComparisonPanel from '../comparison/ComparisonPanel';
import { useCallback, useEffect, useState } from 'react';
import { listExecutions, type Execution } from '../../api/executions';
import { useAsyncResource } from '../../hooks/useAsyncResource';
import UploadForm from './UploadForm';
import ExecutionList from './ExecutionList';

export default function ExecutionWorkspace({ token, onUnauthorized }: { token: string; onUnauthorized: () => void }) {
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<Execution[]>([]);
  function toggle(execution: Execution) {
    setSelected(previous => previous.some(item => item.id === execution.id)
      ? previous.filter(item => item.id !== execution.id)
      : previous.length < 2 ? [...previous, execution] : previous);
  }
  function remove(id: string) { setSelected(previous => previous.filter(item => item.id !== id)); }
  const load = useCallback((signal: AbortSignal) => listExecutions(token, offset, signal), [token, offset]);
  const { resource, refresh } = useAsyncResource(load);
  useEffect(() => { if (resource.state === 'error' && resource.error.status === 401) onUnauthorized(); }, [resource, onUnauthorized]);
  function saved() { if (offset !== 0) setOffset(0); else refresh(); }
  return <><ComparisonPanel selected={selected} token={token} onRemove={remove} onUnauthorized={onUnauthorized} /><div className="workspace"><UploadForm token={token} onSaved={saved} onUnauthorized={onUnauthorized} /><ExecutionList resource={resource} refresh={refresh} onPage={setOffset} selected={selected} onToggle={toggle} /></div></>;
}
