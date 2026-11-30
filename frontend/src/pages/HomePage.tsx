import { useToast } from '../components/ui/ToastProvider';
import { useCallback, useState } from 'react';
import { getHealth } from '../api/health';
import { useAsyncResource } from '../hooks/useAsyncResource';
import ConnectionStatus from '../components/ConnectionStatus';
import PilotAccess from '../components/PilotAccess';
import ExecutionWorkspace from '../components/executions/ExecutionWorkspace';
import Button from '../components/ui/Button';

export default function HomePage() {
  const { clear } = useToast();
  const [token, setToken] = useState('');
  const [reason, setReason] = useState('');
  const { resource: health, refresh } = useAsyncResource(getHealth);
  const unauthorized = useCallback(() => { clear(); setToken(''); setReason('El acceso ya no es válido. Volvé a ingresar la credencial del piloto.'); }, [clear]);
  function connect(credential: string) { setToken(credential); setReason(''); }
  return (
    <div className="app">
      <header className="header">
        <a className="brand" href="/" aria-label="Tomografía cuántica, inicio"><span className="brand-icon" aria-hidden="true">ψ</span> Tomografía cuántica</a>
        {token ? <Button variant="secondary" onClick={() => { clear(); setToken(''); setReason(''); }}>Cerrar acceso</Button> : <span className="version-label">Piloto de investigación</span>}
      </header>
      <main>
        <div className="intro">
          <p className="eyebrow">COLECCIÓN DE TOMOGRAFÍAS</p>
          <h1>Tus ejecuciones,<br className="desktop-break" /> en un solo lugar.</h1>
          <p className="lead">Cargá resultados completos y compará las mediciones de dos ejecuciones, base por base.</p>
        </div>
        {token ? <ExecutionWorkspace key={token} token={token} onUnauthorized={unauthorized} /> : <PilotAccess onConnect={connect} reason={reason} />}
        <details className="connection-details"><summary>Estado de conexión con la API</summary>
          <ConnectionStatus connection={health.state === 'ready' ? { state: 'connected', health: health.data } : health.state === 'error' ? { state: 'error', message: health.error.message } : { state: 'loading' }} onRetry={refresh} />
        </details>
      </main>
      <footer>Proyecto de tesina · Tomografía cuántica<span>Colección compartida del piloto</span></footer>
    </div>
  );
}
