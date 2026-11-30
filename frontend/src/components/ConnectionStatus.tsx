import Button from './ui/Button';
import type { HealthResponse } from '../api/health';

export type Connection =
  | { state: 'loading' }
  | { state: 'connected'; health: HealthResponse }
  | { state: 'error'; message: string };

type Props = { connection: Connection; onRetry: () => void };

export default function ConnectionStatus({ connection, onRetry }: Props) {
  const connected = connection.state === 'connected';
  return (
    <section className="connection-card" aria-labelledby="connection-title">
      <div className="connection-heading">
        <div>
          <p className="eyebrow">ESTADO DE LA APLICACIÓN</p>
          <h2 id="connection-title">Conexión con el servidor</h2>
        </div>
        <span className={`badge ${connection.state}`} aria-live="polite">
          <span className="dot" aria-hidden="true" />
          {connected ? 'Conectado' : connection.state === 'loading' ? 'Comprobando…' : 'Sin conexión'}
        </span>
      </div>
      <div className="connection-body" role="status">
        <p>{connected ? 'La aplicación se comunicó correctamente con el servidor.' : connection.state === 'error' ? connection.message : 'Consultando el estado del servidor…'}</p>
        {connected && <p className="detail">Servicio: {connection.health.service} · Versión {connection.health.version}</p>}
      </div>
      <Button disabled={connection.state === 'loading'} onClick={onRetry}>
        {connection.state === 'loading' ? 'Comprobando…' : connected ? 'Comprobar de nuevo' : 'Reintentar conexión'}
      </Button>
    </section>
  );
}
