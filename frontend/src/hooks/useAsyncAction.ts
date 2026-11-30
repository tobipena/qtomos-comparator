import { useEffect, useRef, useState } from 'react';
import { asApiError, type ApiError } from '../api/client';

// Los envíos nacen del evento del formulario, nunca de un efecto de renderizado.
export function useAsyncAction() {
  const active = useRef<AbortController | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  useEffect(() => () => { active.current?.abort(); }, []);
  async function run<T>(operation: (signal: AbortSignal) => Promise<T>): Promise<T | undefined> {
    if (active.current && !active.current.signal.aborted) return;
    const controller = new AbortController();
    active.current = controller;
    setPending(true); setError(null);
    try {
      const result = await operation(controller.signal);
      return controller.signal.aborted ? undefined : result;
    } catch (cause) {
      if (!controller.signal.aborted) setError(asApiError(cause));
    } finally {
      if (!controller.signal.aborted) { setPending(false); active.current = null; }
    }
  }
  return { run, pending, error, clearError: () => setError(null) };
}
