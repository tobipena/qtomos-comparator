import { useEffect, useState } from 'react';
import { asApiError, type ApiError } from '../api/client';

export type Resource<T> = { state: 'loading' } | { state: 'error'; error: ApiError } | { state: 'ready'; data: T };

export function useAsyncResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [resource, setResource] = useState<Resource<T>>({ state: 'loading' });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResource({ state: 'loading' });
    load(controller.signal).then(data => {
      if (!controller.signal.aborted) setResource({ state: 'ready', data });
    }).catch(error => {
      if (!controller.signal.aborted) setResource({ state: 'error', error: asApiError(error) });
    });
    return () => controller.abort();
  }, [load, revision]);
  return { resource, refresh: () => setRevision(value => value + 1) };
}
