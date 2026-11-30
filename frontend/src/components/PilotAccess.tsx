import { useState, type FormEvent } from 'react';
import { listExecutions } from '../api/executions';
import { useAsyncAction } from '../hooks/useAsyncAction';
import Button from './ui/Button';
import Field from './ui/Field';
import Notice from './ui/Notice';

export default function PilotAccess({ onConnect, reason }: { onConnect: (token: string) => void; reason: string }) {
  const [credential, setCredential] = useState('');
  const { run, pending, error } = useAsyncAction();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = credential.trim();
    const result = await run(signal => listExecutions(token, 0, signal));
    if (result) { setCredential(''); onConnect(token); }
  }
  return <section className="panel access-panel" aria-labelledby="access-title">
    <div><p className="eyebrow">ACCESO COMPARTIDO</p><h2 id="access-title">Abrí la colección del piloto</h2><p>Ingresá la credencial para cargar y consultar ejecuciones.</p></div>
    <form onSubmit={submit} aria-busy={pending}>
      <Field id="credential" label="Credencial del piloto" hint="Se usa solo en esta pestaña. Al recargar o cerrar el acceso, tendrás que ingresarla de nuevo.">
        <input id="credential" type="password" autoComplete="off" value={credential} onChange={event => setCredential(event.target.value)} required disabled={pending} aria-describedby="credential-hint" />
      </Field>
      {reason && <Notice>{reason}</Notice>}
      {error && <Notice kind="error">{error.message}</Notice>}
      <Button type="submit" busy={pending} disabled={!credential.trim()}>{pending ? 'Comprobando acceso…' : 'Abrir colección'}</Button>
    </form>
  </section>;
}
