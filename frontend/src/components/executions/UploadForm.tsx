import { useEffect, useRef, useState, type FormEvent } from 'react';
import { checkFile, uploadExecution } from '../../api/executions';
import { useAsyncAction } from '../../hooks/useAsyncAction';
import Button from '../ui/Button';
import Field from '../ui/Field';
import { useToast } from '../ui/ToastProvider';

type Props = { token: string; onSaved: () => void; onUnauthorized: () => void };
export default function UploadForm({ token, onSaved, onUnauthorized }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const { show, replay, hasLast } = useToast();
  const { run, pending, error, clearError } = useAsyncAction();
  const fileError = file ? checkFile(file) : null;
  useEffect(() => {
    if (!error) return;
    if (error.status === 401) { onUnauthorized(); return; }
    const path = error.path ? ` Ubicación: ${error.path}.` : '';
    const uncertain = error.status === 0 ? ' No pudimos confirmar el guardado. Actualizá el listado antes de reintentar; repetir el mismo archivo no crea un duplicado.' : '';
    show({ kind: 'error', title: 'No se pudo confirmar la carga', message: error.message + path + uncertain });
  }, [error, onUnauthorized, show]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || fileError || pending) return;
    const saved = await run(signal => uploadExecution(token, file, name, description, signal));
    if (saved) {
      show({
        kind: saved.created ? 'success' : 'info',
        title: saved.created ? 'Ejecución guardada' : 'Este archivo ya estaba cargado',
        message: `${saved.execution.display_name}. ID: ${saved.execution.id}.${saved.created ? '' : ' Se conservaron el nombre y la descripción originales.'}`,
      });
      setFile(null); setName(''); setDescription('');
      if (input.current) input.current.value = '';
      onSaved();
    }
  }
  return <section className="panel" aria-labelledby="upload-title">
    <p className="eyebrow">NUEVA EJECUCIÓN</p><h2 id="upload-title">Cargar una tomografía</h2>
    <p className="section-description">JSON de tomografías completas: 3 qubits y 27 bases de medición.</p>
    <form onSubmit={submit} aria-busy={pending}>
      <fieldset disabled={pending}>
        <Field id="tomography-file" label="Archivo JSON" hint="Un archivo por carga. Máximo 1 MiB (1.048.576 bytes).">
          <input ref={input} id="tomography-file" type="file" accept=".json,application/json" required aria-describedby="tomography-file-hint" aria-invalid={Boolean(fileError)} onChange={event => {
            const chosen = event.target.files?.[0] ?? null;
            setFile(chosen); clearError();
            const problem = chosen ? checkFile(chosen) : null;
            if (problem) show({ kind: 'error', title: 'Revisá el archivo seleccionado', message: problem });
          }} />
        </Field>
        <Field id="execution-name" label="Nombre de la ejecución (opcional)" hint="Si lo dejás vacío, usamos el nombre del archivo.">
          <input id="execution-name" value={name} maxLength={200} onChange={event => setName(event.target.value)} aria-describedby="execution-name-hint" placeholder="Por ejemplo, GHZ · simulación 2" />
        </Field>
        <Field id="execution-description" label="Descripción (opcional)" hint="Hasta 1000 caracteres. Podés anotar el contexto, origen o comentarios de la ejecución.">
          <textarea id="execution-description" value={description} maxLength={1000} rows={4} onChange={event => setDescription(event.target.value)} aria-describedby="execution-description-hint" />
        </Field>
      </fieldset>
      <Button type="submit" busy={pending} disabled={!file || Boolean(fileError)}>{pending ? 'Validando y guardando…' : 'Guardar ejecución'}</Button>
      {hasLast && <Button variant="secondary" onClick={replay}>Ver último aviso de carga</Button>}
    </form>
  </section>;
}
